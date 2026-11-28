# Contributing to Project 90

Every skill in `project-90` represents one slice of the 90% of repetitive tasks that should never need a frontier model again.

## Promotion bar (Zero Failures)

A PR that adds or updates a skill is ready to merge when all of the following pass:

1. **Taxonomy fit:** The task is registered in `registry/tasks.json` and clearly belongs in the repetitive 90% (repeatable structure, bounded decisions, deterministic verification).
2. **Toaster budget:**
   - Verified on a model **<= 3B parameters** (reference: `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M` via Ollama or `llama-server`).
   - `SKILL.md` is **<= 250 lines** (<= 120 lines preferred for 1B–2B context efficiency).
   - Runtime dependencies are zero (Python 3.11+ stdlib) unless explicitly justified in `manifest.json`.
3. **Honest split:**
   - `evals/dev.jsonl`: >= 5 cases used while distilling and iterating on the skill.
   - `evals/heldout.jsonl`: >= 10 diverse blind cases never tuned against directly.
4. **Deterministic checker (`scripts/check.py`):**
   - Exits `0` only when every acceptance criterion passes.
   - Prints actionable `FIX:` lines on failure so a small model can self-correct inside the checker loop.
   - Covered by negative unit tests in `tests/` proving the checker actually catches broken outputs.
5. **0-failure evidence:**
   - Bare baseline and distilled runs are recorded under `results/<task>/` on the same held-out split (`--seeds 3`, i.e., >= 30 blind trials).
   - Distilled run has **0 failures** (`failures == 0`).
   - `docs/SCOREBOARD.md` is regenerated via `p90 scoreboard --write`.

## How to add a new P90 Certified skill

```sh
# 0. Check P90 Certified skills first so we never duplicate an existing skill under scope
PYTHONPATH=src python3 -m p90 search "<your repetitive task>"

# 1. Copy the template
cp -r skills/_template skills/<task-id>

# 2. Fill in manifest.json (including scope & tags), evals/dev.jsonl, evals/heldout.jsonl, and scripts/check.py
# 3. Distill from a frontier teacher session using the P90 skill + skill-distill (see METHODOLOGY.md)
# 4. Iterate on dev.jsonl until 0 failures, then run the blind heldout A/B:
PYTHONPATH=src python3 -m p90 eval <task-id> --mode both --split heldout --seeds 3 --save

# 5. Run the P90 Certification gate, unit tests, scoreboard, and searchable site build
PYTHONPATH=src python3 -m p90 certify <task-id> --write-cert
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify
PYTHONPATH=src python3 -m p90 scoreboard --write
PYTHONPATH=src python3 -m p90 build-site
```

See [`CERTIFICATION.md`](CERTIFICATION.md) for the full **P90 Certified** specification and the boundary between official first-party repo skills (authored and safety-vetted by us) vs. third-party skills bearing a P90 Certified badge (zero-failure `<= 3B` reliability only; not safety-vetted by Students of Local).

See [`docs/CONTRIBUTING-PUBLISH.md`](docs/CONTRIBUTING-PUBLISH.md) for the PR trust split, `needs-donovan-approval` gate, auto-merge behavior, and GitHub Pages publishing rules.

Follow the Students of Local org rules: least maintenance wins, one skill per PR, claim only what you ran, swallow no errors, leave out private paths and secrets.
