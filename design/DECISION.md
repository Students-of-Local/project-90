# Project 90 (P90) — Identity & Site Design Decision

**Date:** 2026-11-28  
**Branch:** `design/p90-identity-2026-11-28`  
**Contact sheets:**
- References: [`design/contact-sheets/refs-contact-sheet.png`](contact-sheets/refs-contact-sheet.png) ([manifest](refs/MANIFEST.md))
- Logo directions: [`design/contact-sheets/logo-directions.png`](contact-sheets/logo-directions.png) ([10 SVGs](logo-directions/))
- Site directions: [`design/contact-sheets/site-directions.png`](contact-sheets/site-directions.png) ([4 staged HTML directions](site-directions/))

---

## 1. Logo Decision: Direction 01 — Vernier Precision 90% Dial (with Direction 02 Archival Paper Companion)

### Chosen direction
We keep the canonical **`324° / 36°` Precision 90% Dial geometry** and the **`Students-of-Local` obsidian / ember / amber / gold / teal / cream palette** from `brand/BRAND.md`, upgraded to **Direction 01 (`01-vernier-dial-dark.svg`)** as the primary emblem with **Direction 02 (`02-vernier-dial-light.svg`)** as the archival paper/print plate and an optical-sized **`favicon.svg`** for `16–32 px` surfaces.

### Why it beat the current shipped mark and the other 9 directions
1. **Upgrades craft from "app icon" to calibrated scientific instrument.** The previous `brand/logo.svg` relied on a soft `feGaussianBlur` neon glow, thick round-capped dashes (`stroke-width="22"`) that fused into grey blobs across the 36° gap, system `<text>` that drifted across renderers, and unreadable `0 FAIL · ≤3B` micro-text at small sizes. Direction 01 removes the blur completely, cuts the 324° arc cleanly with flat-butt terminations, marks the 36° open frontier sector (`12:00` to `1:12`) with a crisp hairline track and 5 fine radial vernier ticks, adds 10 outer decile ticks (one every 36° = 10%), anchors `0°` with a cream datum index and `36°` with a gold threshold beacon, and sets `P90` in bespoke geometric vector `<path>` letterforms (zero cross-platform font drift).
2. **Optical sizing for favicons and monochrome print.** Removing the micro-caption inside the icon makes the `P90` monogram immediately legible at `32 px` on both light and dark browser tabs (verified in the contact sheet's `32px favicon test` strip). Shipping a dedicated optical-sized `favicon.svg` + `favicon-32.png` + `apple-touch-icon.png` + `mark-mono.svg` ensures crisp rendering from `16 px` tabs to ACM-format black-and-white PDF figures.
3. **Why alternatives were rejected:**
   - *03 (Optical Reticle)* & *07 (Dual-Stage Seal)*: Fine concentric rings and inner teal arcs lose clarity below `48 px` and introduce too many competing visual weights.
   - *04 (Swiss Split Ring)* & *10 (Two-Ink Lab Stamp)*: Strong small-size clarity, but sacrifice the calibrated vernier precision that distinguishes a scientific benchmark from a generic progress spinner.
   - *05 (Exploded 10% Wedge)*: Visually interesting, but looks closer to a business pie-chart graphic than an instrument gauge.
   - *06 (Linear 10-Decile Bar)*: Abandons the established `324° / 36°` geometry without beating it on recognition or square icon density; micro-labels collapse at `32 px`.
   - *08 (Academic Hairline)*: Refined at large sizes, but the `10 px` stroke thins out too much at `16–32 px` favicon scale.
   - *09 (Integrated P-Dial)*: Dropping `"90"` loses the core numerical thesis (`P90`) at first glance.

---

## 2. Site Decision: Direction A — ACM Monograph & Live Proof Table

### Chosen direction
**Direction A (`01-acm-monograph`)**, refined with single-line tabular proof columns, live visual bare-vs-distilled delta bars, and styled on-site HTML documentation pages.

### Why it beat Directions B, C, and D
1. **Scientific / ACM-adjacent register.** Influenced by *Distill*, *Transformer Circuits*, *Thinking Machines Lab*, and *Epoch AI*, Direction A pairs warm archival paper (`#FAF8F4`) in light mode and deep obsidian (`#0E1116`) in dark mode with classical editorial serif display typography (`Charter / Iowan Old Style / Liberation Serif / Georgia`), clean system sans UI, and tabular monospace data (`font-variant-numeric: tabular-nums`). It reads like a serious empirical research monograph and living benchmark appendix rather than a startup landing page.
2. **Promotes measured A/B proof above the catalog.** On the previous site, the actual empirical evidence (`0/30 → 30/30` on `conventional-commit` and `12/30 → 30/30` on `invoice-extract` on `LFM3-1.7B`, `0` failures across `60` blind trials) was compressed into small green badges inside a long list. Direction A elevates **Table 1 — Live Held-Out A/B Proof (Bare vs. Distilled)** right beneath the KPI hairline strip, with direct links to each skill's `SKILL.md`, blind eval JSONs, certification receipt, and one-click reproduction CLI.
3. **Why alternatives were rejected:**
   - *Direction B (Wide Benchmark Atlas)*: Boxed cards and a two-column sidebar add visual chrome closer to a SaaS developer console than a research publication, and split attention on narrower viewports.
   - *Direction C (Scientific Archive)*: Clean and honest, but overly austere/monospaced-dense for the project's primary public entry point.
   - *Direction D (Telemetry Console)*: Rounded header bars, KPI stat cards, and heavy containers drift toward startup dashboard tropes.

### Navigation, Theme, and Documentation Architecture (Donovan's Added Scope)
- **No Theme button in header/nav:** Removed the `Dark`/`Light` button and `localStorage` theme-toggle script completely. The site follows `prefers-color-scheme` automatically with zero flash via CSS custom properties and `<meta name="color-scheme" content="light dark">`.
- **Styled HTML documentation pages (synced from source Markdown):** Nav links (`P90 Skill`, `LFM3 Optimizer`, `Security`) and in-page links (`Certification`, `Methodology`) now route to first-class styled HTML pages on `/p90/` (`./p90-skill.html`, `./lfm3-optimizer.html`, `./security.html`, `./certification.html`, `./methodology.html`) sharing `site/styles.css` and the exact site masthead/navigation rather than sending visitors to raw `.md` files on GitHub.
- **Automated single-source sync:** `src/p90/site_docs.py` deterministically renders those five HTML pages directly from `skill/SKILL.md`, `ops/lfm3-inference-optimisation/SKILL.md`, `SECURITY.md`, `CERTIFICATION.md`, and `METHODOLOGY.md`, and is invoked automatically by `python3 -m p90 build-site` (which `.github/workflows/pages.yml` and `.github/workflows/ci.yml` already run). Each rendered page also links back to its canonical source Markdown file on GitHub for full transparency.

---

## 3. Data Integrity & Surfaced Count Discrepancy

No metrics, skills, or trial counts were invented. Every number displayed on the site comes directly from `site/catalog.json` (regenerated via `PYTHONPATH=src python3 -m p90 build-site`).

During our audit of `origin/main` (`895eac4`), we found an existing count disagreement between files in the repo and explicitly surface it here rather than papering over it:

| Source in Repo | Reported Task Count | Reported Domain Count | Verified Skills / Trials | Reason for Discrepancy |
|---|---:|---:|---|---|
| `site/catalog.json` (built by `src/p90/catalog.py`) | **1,010** | **52** | 2 certified skills (3 fulfilled tasks), 60/60 blind trials, 0 failures, 2 external sibling-repo tasks, 1,005 open | Loads `registry/tasks.json` (101 tasks) **plus** all 15 domain shard files in `registry/domains/*.json` (909 tasks). |
| `README.md` | **1,010** | **52** | 2 certified skills (3 fulfilled tasks), 60/60 blind trials, 0 failures | Matches full sharded registry (`registry/tasks.json` + `registry/domains/*.json`). |
| `docs/SCOREBOARD.md` (built by `src/p90/scoreboard.py`) | **101** | **8** | 2 verified skills, 60 blind distilled trials, 0 failures | `src/p90/scoreboard.py` currently reads only `registry/tasks.json` (line 32) and does not call `load_all_registry_tasks()` to include `registry/domains/*.json`. Left untouched in this design PR to avoid colliding with parallel registry/distillation threads and CI's `diff -u docs/SCOREBOARD.md` check. |
| Prior `site/index.html` `<meta name="description">` | `120+` | — | — | Stale static meta description from an earlier catalog revision; updated in this PR to match the real `1,010`-task / `52`-domain scope. |

The redesigned homepage cites `site/catalog.json` dynamically (`1,010` canonical tasks across `52` domains; `3` fulfilled by `2` certified skills; `60/60` blind held-out trials; `0` failures) and includes an explicit provenance footnote distinguishing the full sharded registry (`1,010` tasks) from the core root file (`101` tasks in `registry/tasks.json`).
