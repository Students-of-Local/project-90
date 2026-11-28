# Project 90

> "My hypothesis is that 90% of repetitive tasks can be done by small models like LFM3 1.7B. And I am currently testing that hypothesis. More about this soon."

Project 90 researches and maps the **90% of repetitive tasks** people currently throw at frontier cloud models, uses smarter teacher models plus [`skill-distill`](https://github.com/sybil-solutions/skill-distill) to distill each task into a self-contained skill, and holds every skill to one unforgiving standard:

- **Toaster-class ceiling:** **<= 3B parameters** (reference student: `LFM3-1.7B` Q4_K_M, **1.1 GB** on disk, CPU-viable).
- **Zero failures to ship:** **100% pass rate (0 failures)** on blind held-out evals across 3 seeds, verified by deterministic checkers that cannot be fooled.
- **Honest A/B proof:** Every verified skill ships both the **bare** small-model baseline and the **distilled** result on the exact same blind split, model, and sampling settings.

---

## Live Proof on `LFM3-1.7B` (1.1 GB Q4_K_M)

Full auto-generated scoreboard: [`docs/SCOREBOARD.md`](docs/SCOREBOARD.md). Raw per-trial JSON evidence: [`results/`](results).

| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Avg Latency | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [`conventional-commit`](skills/conventional-commit) | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | **30/30 (100.0%)** | **+100.0 pp** | **0** | 1.07 | 844 ms | **VERIFIED** |
| [`invoice-extract`](skills/invoice-extract) | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | **30/30 (100.0%)** | **+60.0 pp** | **0** | 1.20 | 3,671 ms | **VERIFIED** |

60 out of 60 blind held-out trials passed with **0 failures** on a 1.1 GB model running locally at ~85–93 tok/s.

---

## Why Small Models Fail Bare — And Why Distilled Skills Hit 0 Failures

Running `LFM3-1.7B` live on both pilots surfaced four concrete, repeatable rules for toaster-class distillation (documented in [`METHODOLOGY.md`](METHODOLOGY.md)):

1. **Scripts beat prose (P vs NP).** Bare `LFM3-1.7B` went **0/30** freehand-formatting Conventional Commits (wrapping in markdown fences, leaking syntax, missing `BREAKING CHANGE:` footers). Letting the 1.7B model fill a bounded 5-key JSON decision card rendered by a 50-line deterministic `render.py` + verified by `check.py` lifted it to **30/30 (0 failures)** in **844 ms**.
2. **Strict two-layer verification (zero leakage).**
   - **Layer 1 (`runtime`):** Runs inside the student's retry loop and in real production. Sees **only** the task input and the student's output (e.g., cent-level `sum(items) + tax - discount == total` reconciliation, ISO calendar validation, diff-grounded checks) and prints crisp `FIX:` diagnostics.
   - **Layer 2 (`grade`):** Runs **once after the student stops** against hidden `expected` labels in `evals/heldout.jsonl`. The student never sees Layer 2.
3. **Toaster prompt hygiene matters hugely.** Leaving YAML frontmatter (`name: conventional-commit`) in the system prompt caused `LFM3-1.7B` to emit `conventional-commit(auth): ...` as the commit type; putting triple-backtick fences inside `SKILL.md` caused it to imitate fences even when explicitly forbidden.
4. **Control thinking budgets on bounded tasks.** Unbounded `think: true` on `LFM3-1.7B` burned 2048+ tokens in reasoning loops (~25–30s), while `think: false` with a tight distilled skill + deterministic checker solved both tasks at **100%** in **0.8–3.7s**.

---

## Research: Mapping the 90%

[`research/TAXONOMY.md`](research/TAXONOMY.md) and [`registry/tasks.json`](registry/tasks.json) map **32 high-frequency repetitive tasks across 8 domains**:

| Domain | Tasks |
| --- | --- |
| **Developer Git & Repo Hygiene** | `conventional-commit` *(verified)*, `pr-description`, `changelog-entry`, `issue-triage`, `gitignore-scaffold` |
| **Data Extraction & Normalization** | `invoice-extract` *(verified)*, `csv-normalize`, `log-timeline`, `contact-extract`, `table-convert` |
| **Meetings, Email & Comms Ops** | `meeting-actions`, `email-triage`, `support-routing`, `standup-rollup` |
| **Code Maintenance & Transforms** | `pure-unit-tests`, `docstring-sync`, `regex-builder`, `sql-query-gen`, `config-migrate` |
| **Personal Finance, Files & Calendar** | `expense-categorize`, `calendar-ics`, `file-rename-plan`, `subscription-audit` |
| **Content, Docs & Knowledge Ops** | `transcript-chapters`, `faq-from-docs`, `release-post`, `glossary-extract` |
| **Sysadmin, DevOps & Local Ops** | `cron-builder`, `dockerfile-audit`, `env-example-sync` |
| **Proven Sibling Benchmarks** | [`smoothstone`](https://github.com/Students-of-Local/smoothstone) (parametric 3D printing on `LFM3-1.7B`), [`plutarch`](https://github.com/Students-of-Local/plutarch) (short documentaries) |

---

## Quickstart (Zero External Dependencies)

Requires Python 3.11+ (stdlib only) and a local `<= 3B` model served by Ollama or any OpenAI-compatible server (`llama-server`, `mlx_lm.server`, etc.).

```sh
git clone https://github.com/Students-of-Local/project-90
cd project-90

# 1. Validate repo structure, toaster caps, and checker unit tests (no LLM needed)
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# 2. Pull the reference toaster model (1.1 GB) and verify it responds
ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
PYTHONPATH=src python3 -m p90 check-model

# 3. Reproduce the blind held-out A/B evals (bare vs distilled, 3 seeds)
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3
PYTHONPATH=src python3 -m p90 eval invoice-extract --mode both --split heldout --seeds 3

# 4. List all 32 cataloged tasks or regenerate the scoreboard
PYTHONPATH=src python3 -m p90 list
PYTHONPATH=src python3 -m p90 scoreboard --write
```

Using `llama-server` or another OpenAI-compatible endpoint instead of Ollama:

```sh
PYTHONPATH=src python3 -m p90 eval invoice-extract \
  --backend openai --base-url http://127.0.0.1:8080 --model LFM3-1.7B
```

---

## Distilling a New Skill with `skill-distill`

Project 90 pairs directly with [`sybil-solutions/skill-distill`](https://github.com/sybil-solutions/skill-distill) (via [`adapters/ollama-skill-distill.sh`](adapters/ollama-skill-distill.sh) and `p90 distill-init <task>`). See [`METHODOLOGY.md`](METHODOLOGY.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md) for the full 6-step teacher-to-toaster distillation loop and 0-failure promotion bar.

```text
project-90/
├── research/TAXONOMY.md           # The 90% vs 10% boundary & 32-task catalog
├── registry/tasks.json            # Machine-readable task registry & status
├── docs/SCOREBOARD.md             # Auto-generated blind held-out A/B scoreboard
├── src/p90/                       # Zero-dependency eval, gate, & scoreboard CLI
├── adapters/                      # Bridge for sybil-solutions/skill-distill -> Ollama
├── skills/
│   ├── _template/                 # Starter scaffold for new skills
│   ├── conventional-commit/       # VERIFIED: 0/30 bare -> 30/30 distilled (0 failures)
│   └── invoice-extract/           # VERIFIED: 12/30 bare -> 30/30 distilled (0 failures)
├── results/                       # Checked-in JSON evidence from real local runs
└── tests/                         # Unit tests + negative tests proving checks can fail
```

## License

MIT.
