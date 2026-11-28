<p align="center">
  <img src="brand/banner.svg" width="100%" alt="Project 90: Precision 90% Dial — Zero-Failure Skills for <=3B Toaster Models">
</p>

<p align="center">
  <a href="https://dbaney.com/p90/"><img src="https://img.shields.io/badge/Live%20Directory-dbaney.com%2Fp90-E07A2F?style=flat-square" alt="Live Directory dbaney.com/p90"></a>
  <a href="CERTIFICATION.md"><img src="https://img.shields.io/badge/Bar-0%20Failures%20%E2%89%A43B-2DD4BF?style=flat-square" alt="0 Failures <=3B"></a>
  <a href="SECURITY.md"><img src="https://img.shields.io/badge/Security-AST%20%2B%20ClamAV%20First-A9431F?style=flat-square" alt="Security First"></a>
  <a href="registry/tasks.json"><img src="https://img.shields.io/badge/Canonical%20Scope-100%20Tasks%20(12%20Domains)-243142?style=flat-square" alt="100 Canonical Tasks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F4C76E?style=flat-square" alt="MIT License"></a>
</p>

> "My hypothesis is that 90% of repetitive tasks can be done by small models like LFM3 1.7B. And I am currently testing that hypothesis. More about this soon."

**Project 90 (P90)** is an open **monorepo** and searchable skill directory ([**dbaney.com/p90**](https://dbaney.com/p90/)) mapping the **90% of repetitive tasks** people currently send to frontier cloud models, distilling each task into a self-contained skill via [`skill-distill`](https://github.com/sybil-solutions/skill-distill), and holding every skill in the monorepo to a strict **two-stage gate**:

1. **Stage 1 — Deep Security & Virus Scan (FIRST, Zero Execution):** Hardened static/AST/Unicode/entropy scanner (`p90 scan --strict`) + ClamAV virus scan + human maintainer review **before any skill code runs**.
2. **Stage 2 — Independent P vs NP Verification (`0 Failures <= 3B`):** Maintainers and trusted verifiers independently run blind held-out A/B evals (`>= 30` trials across `>= 3` seeds) on a `<= 3B` toaster model (reference: `LFM3-1.7B` Q4_K_M, **1.1 GB**). Even 1 failure blocks certification.

One skill in the monorepo can fulfill **multiple canonical tasks** ("two birds with one stone") and continues to improve over time via PRs.

---

## Live Proof on `LFM3-1.7B` (1.1 GB Q4_K_M)

Full auto-generated scoreboard: [`docs/SCOREBOARD.md`](docs/SCOREBOARD.md) · Searchable directory: [**dbaney.com/p90**](https://dbaney.com/p90/) · Canonical scope JSON: [`registry/tasks.json`](registry/tasks.json)

| Skill (Monorepo) | Fulfills Tasks | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Failures | Latency | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [`conventional-commit`](skills/conventional-commit) | `conventional-commit` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | **30/30 (100.0%)** | **+100.0 pp** | **0** | 844 ms | **P90 CERTIFIED** |
| [`invoice-extract`](skills/invoice-extract) | `invoice-extract`, `receipt-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | **30/30 (100.0%)** | **+60.0 pp** | **0** | 3,671 ms | **P90 CERTIFIED** |

**60/60 blind held-out trials passed (0 failures)** across 3 fulfilled canonical tasks on a 1.1 GB model at ~85–93 tok/s.

---

## Security & Certification Boundary

- **Monorepo skills in `Students-of-Local/project-90` (linked in `registry/tasks.json` and `dbaney.com/p90`):** Passed **Stage 1** (hardened zero-execution AST/Unicode/entropy scanner + ClamAV virus scan + human review) **AND Stage 2** (0-failure `<= 3B` P vs NP verification).
- **External third-party skills bearing a `P90 Certified` badge outside this monorepo:** Verified for the `<= 3B` zero-failure capability bar **only** — **not** vetted for safety/security by Students of Local and not linked in `registry/tasks.json` until merged into the monorepo. See [`SECURITY.md`](SECURITY.md) and [`CERTIFICATION.md`](CERTIFICATION.md).

---

## Install the Portable `P90` Skill

Link [`skill/`](skill/SKILL.md) where your agent looks for skills. Whenever you encounter a repetitive task, `P90` checks `registry/tasks.json` / `dbaney.com/p90` **first** so you reuse an existing P90 Certified monorepo skill instead of reinventing it:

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

Requires Python 3.11+ (stdlib only) and any `<= 3B` local model on Ollama or an OpenAI-compatible server (`llama-server`, `mlx_lm.server`, etc.).

```sh
# 1. Search canonical P90 tasks before building a new skill
PYTHONPATH=src python3 -m p90 search "write git commit message"
PYTHONPATH=src python3 -m p90 search "extract receipt json"
PYTHONPATH=src python3 -m p90 search --remote "invoice"

# 2. Run Stage 1 deep security scan + full repo verification (no LLM needed)
PYTHONPATH=src python3 -m p90 scan --strict skills/ skill/
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# 3. Pull the reference toaster student (1.1 GB) and verify the <=3B cap
ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
PYTHONPATH=src python3 -m p90 check-model

# 4. Run Stage 2 blind held-out A/B evals (bare vs distilled, 3 seeds)
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3
PYTHONPATH=src python3 -m p90 eval invoice-extract --mode both --split heldout --seeds 3

# 5. Certify, update scoreboard, and rebuild the searchable catalog
PYTHONPATH=src python3 -m p90 certify conventional-commit --write-cert
PYTHONPATH=src python3 -m p90 scoreboard --write
PYTHONPATH=src python3 -m p90 build-site
```

---

## Why Small Models Fail Bare — And How P90 Hits 0 Failures

1. **Scripts beat prose (P vs NP).** Bare `LFM3-1.7B` went **0/30** freehand-formatting Conventional Commits. Having it emit a bounded 5-key JSON card rendered by a 50-line deterministic `render.py` + verified by `check.py` lifted it to **30/30 (0 failures)** in **844 ms**.
2. **Strict two-layer verification (zero leakage).** Layer 1 (`runtime`) sees only `input` + candidate output during the student's retry loop and in production. Layer 2 (`grade`) checks hidden `expected` ground truth once after the student stops.
3. **Toaster prompt hygiene.** Stripping YAML frontmatter stopped `LFM3-1.7B` from echoing `name: conventional-commit` as a commit type; removing triple-backtick fences inside `SKILL.md` eliminated fence imitation.
4. **Controlled thinking budgets.** Unbounded `think: true` burned 2048+ reasoning tokens (~25–30s), while `think: false` + distilled skill + deterministic checker hit **100%** in **0.8–3.7s**.

---

## Monorepo Architecture

```text
project-90/
├── brand/                         # Precision 90% Dial brand system (SVG/PNG marks, banner, BRAND.md)
├── skill/SKILL.md                 # Portable `P90` meta-skill (search first -> security scan -> distill -> certify)
├── SECURITY.md                    # Two-stage security-first & ClamAV virus-scanning architecture
├── CERTIFICATION.md               # P90 Certified 0-failure <=3B standard
├── METHODOLOGY.md                 # Teacher -> skill-distill -> <=3B student P-vs-NP workflow
├── research/TAXONOMY.md           # The 90% vs 10% boundary research
├── registry/tasks.json            # Canonical list of ALL P90 tasks (100+ seed, shardable to 100,000+)
├── site/                          # Searchable P90 web app (synced to dbaney.com/p90 & GitHub Pages)
├── docs/SCOREBOARD.md             # Auto-generated blind held-out A/B scoreboard
├── src/p90/                       # Zero-dependency CLI: scan, search, eval, certify, verify, build-site
├── adapters/                      # sybil-solutions/skill-distill Ollama bridge
├── skills/                        # All monorepo skills (many-to-one `fulfills` -> registry/tasks.json)
├── results/                       # Checked-in held-out A/B JSON evidence & p90-cert.json records
└── tests/                         # Positive, negative checker & adversarial security scanner tests
```

## License

MIT.
