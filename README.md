<p align="center">
  <img src="brand/banner.svg" width="100%" alt="Project 90: Precision 90% Dial — Zero-Failure Skills for <=3B Toaster Models">
</p>

<p align="center">
  <a href="https://dbaney.com/p90/"><img src="https://img.shields.io/badge/Live%20Directory-dbaney.com%2Fp90-E07A2F?style=flat-square" alt="Live Directory dbaney.com/p90"></a>
  <a href="CERTIFICATION.md"><img src="https://img.shields.io/badge/Bar-0%20Failures%20%E2%89%A43B-2DD4BF?style=flat-square" alt="0 Failures <=3B"></a>
  <a href="SECURITY.md"><img src="https://img.shields.io/badge/Security-AST%20%2B%20ClamAV%20First-A9431F?style=flat-square" alt="Security First"></a>
  <!-- p90:scope-badge:start -->
  <a href="registry/tasks.json"><img src="https://img.shields.io/badge/P90%20Scope-P90%20Certified%3A%203%20tasks%20%282%20skills%29%20%C2%B7%2010%2C974%20awaiting%20tests-243142?style=flat-square" alt="P90 Certified: 3 tasks (2 skills) · 10,974 awaiting tests"></a>
  <!-- p90:scope-badge:end -->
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

<!-- p90:status-summary:start -->
**60/60 blind held-out trials passed (0 failures)** — P90 Certified: 3 tasks (2 skills) · 10,974 awaiting tests across 59 domains on a 1.1 GB model at ~85–93 tok/s.
<!-- p90:status-summary:end -->

### Live Site Updates (`dbaney.com/p90`)

`p90 build-site` emits both `site/catalog.json` and a compact `site/status.json` (containing `build_id`, full `git_sha`, `generated_utc`, headline/KPI `stats`, and the latest 10 logged eval/certify results from `results/`). While a visitor's tab is visible, `site/app.js` polls `./status.json?t=<minute-bucket>` every 60 seconds with `cache: "no-store"`, updates the headline, KPIs, progress bar, and `Updated <relative time> · <short SHA>` commit link in place, and refetches `./catalog.json?v=<new-build-id>` only when `build_id` changes.

- **Expected latency:** ~1–2 minutes after the GitHub Pages deploy finishes (60s poll interval + minute-bucket query-string cache MISS at the edge).
- **Auto-deploy trigger:** [`.github/workflows/pages.yml`](.github/workflows/pages.yml) runs `p90 verify` and `p90 build-site` on every push to `main` (no path filters), including commits that change `results/` or `registry/`.
- **First-load caching caveat:** The `dbaney.com` Cloudflare Worker caches HTML at the edge (600s) and sets browser `Cache-Control: max-age=14400` (4h). When this live poller first ships, returning browsers may need a hard refresh (or to wait for the 4h TTL) to pick up the updated `index.html` and `app.js`; after that, subsequent deploys are picked up automatically via the query-string cache-busted `status.json?t=<minute-bucket>` poll without any Worker changes. See [`docs/LIVE-SITE.md`](docs/LIVE-SITE.md) for details.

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

# 4. Hill-climb a skill on the DEV split only (never touches evals/heldout.jsonl)
PYTHONPATH=src python3 -m p90 climb conventional-commit \
  --endpoint http://127.0.0.1:8090 --seeds 3 --max-iters 6 --think off \
  --teacher openai:http://127.0.0.1:11434:hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M

# 5. Run Stage 2 blind held-out A/B evals (bare vs distilled, 3 seeds)
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3
PYTHONPATH=src python3 -m p90 eval invoice-extract --mode both --split heldout --seeds 3

# 6. Certify, update scoreboard, and rebuild the searchable catalog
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

## LFM3 Multi-Head Blueprint (`gabu-lfm3`) & Inference Optimizer

Project 90 pairs the six `<= 2B` Liquid AI LFM3 specialist heads studied in [`professorpalmer/gabu-lfm3`](https://github.com/professorpalmer/gabu-lfm3) with **fast-language deterministic scripts (Rust / Go / Zig — audited plain-text source, zero prebuilt binaries)** and ships an **LFM3-specialized clone of Sybil's inference optimizer**:

- **LFM3 + Gabu P-vs-NP Task Blueprint ([`research/LFM3-GAUNTLET.md`](research/LFM3-GAUNTLET.md) & [`registry/domains/gabu-lfm3-ops.json`](registry/domains/gabu-lfm3-ops.json)):** Maps high-leverage P-vs-NP tasks across **Data Organization** (`file-organize-plan`, `duplicate-file-resolve`, `photo-doc-filer`, `vault-note-organize`, `dataset-schema-audit`), **Email Connection & Organization** (`email-connect-sync`, `email-folder-rules`, `email-newsletter-digest`, `email-attachment-harvest`, `email-to-actions`, `email-followup-radar`, `email-header-audit`), **Multimodal VL-2B OCR/Charts** (which beat Gemma 4 12B / Qwen3.5-9B / Bonsai 27B at 3–8x speed in Gabu), and **CPU-viable Omni-2B Audio** (`0.74 s/utterance`).
- **LFM3 Inference Optimiser Skill ([`ops/lfm3-inference-optimisation/`](ops/lfm3-inference-optimisation/SKILL.md)):** Cloned from [`sybil-solutions/inference-optimisation-skill`](https://github.com/sybil-solutions/inference-optimisation-skill) (MIT) and pre-loaded with exact measured `LFM3-1.7B` GGUF architecture math (`1,728.8M` params, 13 ShortConv + 5 SWA-256 + **6 global KV layers = 12,288 B/tok FP16**), Gabu 6-head SHA-256 manifest, and ready-to-run ceiling & server configs for laptops, RTX 2060 SUPER 8 GB, and RTX 4070 12 GB.
- **Fast-Language Audited Scripts (`check.rs` / `check.go` / `check.zig`):** `p90 scan --strict` statically audits plain-text Rust/Go/Zig scripts (blocking `unsafe`, network, subprocesses, FFI, and writes) and `p90` compiles audited scripts on demand into a local temp cache for sub-2 ms P-vs-NP verification.

```sh
# Compute exact LFM3-1.7B decode/prefill/KV ceilings on your hardware
python3 ops/lfm3-inference-optimisation/scripts/ceiling.py \
  ops/lfm3-inference-optimisation/examples/ceiling-lfm3-1.7b-rtx4070.json

# Install the LFM3 Inference Optimiser skill alongside P90
ln -s "$PWD/ops/lfm3-inference-optimisation" ~/.claude/skills/lfm3-inference-optimisation
```

---

## Monorepo Architecture

```text
project-90/
├── brand/                         # Precision 90% Dial brand system (SVG/PNG marks, banner, BRAND.md)
├── skill/SKILL.md                 # Portable `P90` meta-skill (search first -> security scan -> distill -> certify)
├── ops/lfm3-inference-optimisation/ # LFM3-specialized clone of sybil-solutions/inference-optimisation-skill (MIT)
├── SECURITY.md                    # Two-stage security-first & ClamAV virus-scanning architecture
├── CERTIFICATION.md               # P90 Certified 0-failure <=3B standard
├── METHODOLOGY.md                 # Teacher -> skill-distill -> <=3B student P-vs-NP workflow
├── research/
│   ├── TAXONOMY.md                # The 90% vs 10% boundary research
│   └── LFM3-GAUNTLET.md           # Gabu 6-head LFM3 + fast-language (Rust/Go/Zig) P-vs-NP blueprint
├── registry/
│   ├── tasks.json                 # Canonical list of P90 tasks (scales 100 -> 100,000+)
│   └── domains/*.json             # Sharded P-vs-NP task packs (auto-merged by p90)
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

### Data Attribution

This product includes information from O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.
