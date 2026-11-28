# Project 90 (P90)

> "My hypothesis is that 90% of repetitive tasks can be done by small models like LFM3 1.7B. And I am currently testing that hypothesis. More about this soon."

Project 90 researches and maps the **90% of repetitive tasks** people currently send to frontier cloud models, uses smarter teacher models plus [`skill-distill`](https://github.com/sybil-solutions/skill-distill) to distill each task into a self-contained skill, and ships the portable **[`P90` skill](skill/SKILL.md)** plus a **searchable P90 directory** ([`site/`](site/index.html)) of **P90 Certified** skills.

Every P90 Certified skill meets one unforgiving standard:

- **Toaster-class ceiling:** **<= 3B parameters** (reference student: `LFM3-1.7B` Q4_K_M, **1.1 GB** on disk, CPU-viable).
- **Zero failures to certify:** **100% pass rate (0 failures)** across `>= 30` blind held-out trials (`>= 10` unseen cases x `>= 3` seeds), verified by deterministic checkers that cannot be fooled.
- **Search first:** Before distilling a new skill, the [`P90` skill](skill/SKILL.md) checks whether a **P90 Certified** skill already covers the user's scope (`p90 search "<task>"`).

---

## P90 Certified vs. Safety (Read This First)

> **P90 Certified is a zero-failure `<= 3B` capability & reliability bar — it is NOT a security or safety audit.**

- **Official skills in `Students-of-Local/project-90` (`skills/`):** Authored, reviewed, and maintained by us — safe, zero-dependency, and **P90 Certified**.
- **Third-party skills displaying P90 Certified:** External authors can run the P90 process (`p90 certify --third-party`) to prove their skill met the strenuous **0 failures under 3B** bar and attach the **P90 Certified** badge. Students of Local does **not** vet or audit external skills for safety or security. See [`CERTIFICATION.md`](CERTIFICATION.md).

---

## Live Proof on `LFM3-1.7B` (1.1 GB Q4_K_M)

Full auto-generated scoreboard: [`docs/SCOREBOARD.md`](docs/SCOREBOARD.md). Searchable catalog JSON: [`site/catalog.json`](site/catalog.json). Raw per-trial JSON evidence: [`results/`](results).

| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Avg Latency | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [`conventional-commit`](skills/conventional-commit) | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | **30/30 (100.0%)** | **+100.0 pp** | **0** | 1.07 | 844 ms | **P90 CERTIFIED** |
| [`invoice-extract`](skills/invoice-extract) | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | **30/30 (100.0%)** | **+60.0 pp** | **0** | 1.20 | 3,671 ms | **P90 CERTIFIED** |

60 out of 60 blind held-out trials passed with **0 failures** on a 1.1 GB model running locally at ~85–93 tok/s.

---

## Install the `P90` Meta-Skill

Link [`skill/`](skill/SKILL.md) where your agent looks for skills so whenever you have a repetitive task, your agent **checks P90 Certified skills first** and otherwise distills & certifies a new `<= 3B` skill:

```sh
git clone https://github.com/Students-of-Local/project-90
cd project-90

ln -s "$PWD/skill" ~/.claude/skills/P90      # Claude Code
ln -s "$PWD/skill" ~/.agents/skills/P90      # Codex
ln -s "$PWD/skill" ~/.pi/agent/skills/P90    # pi
ln -s "$PWD/skill" ~/.omp/agent/skills/P90   # omp
```

---

## Quickstart (Zero External Dependencies)

Requires Python 3.11+ (stdlib only) and a local `<= 3B` model served by Ollama or any OpenAI-compatible server (`llama-server`, `mlx_lm.server`, etc.).

```sh
# 1. Search P90 Certified skills before building anything new
PYTHONPATH=src python3 -m p90 search "git commit message"
PYTHONPATH=src python3 -m p90 search "extract receipt json"
PYTHONPATH=src python3 -m p90 search --remote "invoice"   # works outside the repo

# 2. Validate repo structure, toaster caps, and checker unit tests (no LLM needed)
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# 3. Pull the reference toaster model (1.1 GB) and verify it passes the <=3B gate
ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
PYTHONPATH=src python3 -m p90 check-model

# 4. Reproduce the blind held-out A/B evals (bare vs distilled, 3 seeds)
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3
PYTHONPATH=src python3 -m p90 eval invoice-extract --mode both --split heldout --seeds 3

# 5. Check P90 Certification and rebuild scoreboard + searchable P90 site
PYTHONPATH=src python3 -m p90 certify conventional-commit
PYTHONPATH=src python3 -m p90 scoreboard --write
PYTHONPATH=src python3 -m p90 build-site
```

Using `llama-server` or another OpenAI-compatible endpoint instead of Ollama:

```sh
PYTHONPATH=src python3 -m p90 eval invoice-extract \
  --backend openai --base-url http://127.0.0.1:8080 --model LFM3-1.7B
```

---

## Why Small Models Fail Bare — And Why Distilled Skills Hit 0 Failures

Running `LFM3-1.7B` live on both pilots surfaced four concrete rules for toaster-class distillation (full details in [`METHODOLOGY.md`](METHODOLOGY.md)):

1. **Scripts beat prose (P vs NP).** Bare `LFM3-1.7B` went **0/30** freehand-formatting Conventional Commits. Having it fill a bounded 5-key JSON decision card rendered by a 50-line deterministic `render.py` + verified by `check.py` lifted it to **30/30 (0 failures)** in **844 ms**.
2. **Strict two-layer verification (zero leakage).** Layer 1 (`runtime`) runs inside the student's retry loop and in production using **only** `input` + candidate output. Layer 2 (`grade`) runs **once after the student stops** against hidden `expected` ground truth.
3. **Toaster prompt hygiene matters.** Stripping YAML frontmatter stopped `LFM3-1.7B` from echoing `name: conventional-commit` as the commit type; removing triple-backtick code fences from `SKILL.md` eliminated code-fence imitation.
4. **Control thinking budgets on bounded tasks.** Unbounded `think: true` on `LFM3-1.7B` burned 2048+ thinking tokens (~25–30s), while `think: false` + distilled skill + deterministic checker solved both tasks at **100%** in **0.8–3.7s**.

---

## Research: Mapping the 90%

[`research/TAXONOMY.md`](research/TAXONOMY.md) and [`registry/tasks.json`](registry/tasks.json) map **32 high-frequency repetitive tasks across 8 domains**:

| Domain | Tasks |
| --- | --- |
| **Developer Git & Repo Hygiene** | `conventional-commit` *(P90 Certified)*, `pr-description`, `changelog-entry`, `issue-triage`, `gitignore-scaffold` |
| **Data Extraction & Normalization** | `invoice-extract` *(P90 Certified)*, `csv-normalize`, `log-timeline`, `contact-extract`, `table-convert` |
| **Meetings, Email & Comms Ops** | `meeting-actions`, `email-triage`, `support-routing`, `standup-rollup` |
| **Code Maintenance & Transforms** | `pure-unit-tests`, `docstring-sync`, `regex-builder`, `sql-query-gen`, `config-migrate` |
| **Personal Finance, Files & Calendar** | `expense-categorize`, `calendar-ics`, `file-rename-plan`, `subscription-audit` |
| **Content, Docs & Knowledge Ops** | `transcript-chapters`, `faq-from-docs`, `release-post`, `glossary-extract` |
| **Sysadmin, DevOps & Local Ops** | `cron-builder`, `dockerfile-audit`, `env-example-sync` |
| **Proven Sibling Benchmarks** | [`smoothstone`](https://github.com/Students-of-Local/smoothstone) (parametric 3D printing on `LFM3-1.7B`), [`plutarch`](https://github.com/Students-of-Local/plutarch) (short documentaries) |

---

## Repo Layout

```text
project-90/
├── skill/SKILL.md                 # Portable `P90` meta-skill (search first -> distill -> certify)
├── CERTIFICATION.md               # P90 Certified specification & official vs third-party safety policy
├── METHODOLOGY.md                 # Teacher -> skill-distill -> <=3B student P-vs-NP methodology
├── research/TAXONOMY.md           # The 90% vs 10% boundary & 32-task catalog
├── registry/tasks.json            # Machine-readable task registry
├── site/                          # Searchable P90 web directory (index.html + catalog.json, Pages-ready)
├── docs/SCOREBOARD.md             # Auto-generated blind held-out A/B scoreboard
├── src/p90/                       # Zero-dependency eval, search, certify, scoreboard & site CLI
├── adapters/                      # Bridge for sybil-solutions/skill-distill -> Ollama
├── skills/
│   ├── _template/                 # Starter scaffold for new skills
│   ├── conventional-commit/       # P90 CERTIFIED: 0/30 bare -> 30/30 distilled (0 failures)
│   └── invoice-extract/           # P90 CERTIFIED: 12/30 bare -> 30/30 distilled (0 failures)
├── results/                       # Checked-in JSON evidence & p90-cert.json records
└── tests/                         # Unit tests + negative tests proving checks can fail
```

## License

MIT.
