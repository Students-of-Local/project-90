# Identifying the 90%: Research Taxonomy of Repetitive Tasks

> **Hypothesis:** 90% of repetitive tasks can be done with 0 failures by small local models (<= 3B parameters, like `LFM3-1.7B`) when paired with a frontier-distilled skill and a deterministic runtime checker.

This document defines **what the 90% actually is**, where the **90% vs. 10% boundary** sits, and the concrete catalog of tasks Project 90 is systematically distilling and testing.

---

## 1. Empirical Grounding: What People Actually Do Repetitively

Across large-scale usage studies of everyday LLM and knowledge-worker workflows (including the Anthropic Economic Index, enterprise copilot telemetry, and developer workflow surveys), the vast majority of daily volume clusters around a surprisingly small set of repeatable patterns rather than open-ended invention:

- **Structured transformation & extraction** (turning messy text, logs, receipts, emails, or transcripts into clean JSON, CSV, tables, or forms)
- **Routine software hygiene** (commit messages, PR summaries, changelogs, docstrings, type annotations, boilerplate tests, lint fixes, regex/SQL snippets, config conversions)
- **Triage, classification & routing** (labeling issues, sorting support tickets, categorizing expenses, prioritizing inbox threads, extracting action items)
- **Templated summarization & repurposing** (meeting notes -> action register, long doc -> executive summary / FAQ / changelog / social posts, transcript -> chapters)
- **Deterministic ops & personal admin** (cron schedules, shell dry-run commands, file renaming rules, calendar `.ics` extraction, checklist audits)

These workloads share a structural property: **high repetition, low genuine novelty, and high verifiability.**

---

## 2. The 90% vs. 10% Boundary

| Dimension | The 90% (Project 90 Target — <= 3B + Skill + Checker) | The 10% (Frontier-Reserved) |
| --- | --- | --- |
| **Input/Output Shape** | Bounded schema, convention, grammar, or checklist | Open-ended, unbounded design space |
| **Decision Complexity** | Local rules, finite taxonomy, or lookup against input facts | Deep multi-hop reasoning across unseen systems |
| **Verification Cost (P vs NP)** | Cheap deterministic runtime checker (`check.py` runs in < 50 ms) | Subjective taste, novel architecture, or long-horizon uncertainty |
| **Context Requirement** | Fits cleanly inside 2k–8k tokens (or checkpoints to disk like `smoothstone`) | Requires synthesizing 100k+ tokens of ambiguous cross-file state |
| **Failure Mode** | Mechanical slips (format, math, missed rule) fixable by skill + `FIX:` loop | Conceptual blind spots requiring frontier world knowledge |
| **Examples** | Conventional commits, invoice JSON extraction, meeting action items, expense categorization, cron synthesis, CSV schema mapping, unit test generation for pure functions, parametric 3D parts | Novel distributed-system architecture, unfamiliar zero-day debugging, original literary voice, strategic product pivots |

### Borderline Tasks (How Project 90 Pulls Them Into the 90%)

Many tasks *look* like frontier work only because they are currently done freehand. As [`smoothstone`](https://github.com/Students-of-Local/smoothstone) proved (taking `LFM3-1.7B` from **0/15** writing raw OpenSCAD to **39/40** on blind 3D-printing requests by separating recipe selection from geometry compilation and print checks), a task crosses from the 10% into the 90% whenever we can:

1. **Offload the brittle mechanics** to a deterministic local script or schema validator.
2. **Compress the decision rules** into a literal, <= 150-line tier-S `SKILL.md` distilled by a frontier teacher.
3. **Verify at runtime** with an un-foolable `check.py` that returns exact `FIX:` lines.

---

## 3. The 8 Domains of the 90% (32 Priority Tasks)

The machine-readable catalog lives in [`registry/tasks.json`](../registry/tasks.json). Every task is prioritized by **Frequency × Distillability × Checker Crispness**.

### Domain 1: Developer Git & Repo Hygiene
1. `conventional-commit` — `git diff` -> strict Conventional Commit message *(Pilot 1)*
2. `pr-description` — `git diff` + commit log -> structured PR summary, test plan, and risk checklist
3. `changelog-entry` — merged commits/PRs -> Keep a Changelog formatted release notes
4. `issue-triage` — raw GitHub issue -> standardized labels, severity, component, and repro check
5. `gitignore-scaffold` — repo file tree -> minimal, accurate `.gitignore` with zero redundant globs

### Domain 2: Data Extraction & Normalization
6. `invoice-extract` — messy plain-text receipt/invoice -> strict JSON with exact cent-level math verification *(Pilot 2)*
7. `csv-normalize` — dirty CSV (mixed dates, phones, casing, currencies) -> canonical typed CSV + anomaly report
8. `log-timeline` — raw server/app error logs -> chronological incident timeline JSON (timestamps, error codes, root event)
9. `contact-extract` — email signature / raw text -> normalized vCard / JSON contact record
10. `table-convert` — unstructured prose or messy ASCII/Markdown table -> validated CSV/JSON/Markdown table

### Domain 3: Meetings, Email & Comms Ops
11. `meeting-actions` — raw meeting transcript/notes -> structured JSON action items (owner, task, due date, blocker)
12. `email-triage` — incoming inbox message -> priority tier, category, required action, and concise reply draft
13. `support-routing` — customer support ticket -> queue, urgency, product area, and policy-compliant first response
14. `standup-rollup` — raw git activity + bullet notes -> concise daily standup / weekly status update

### Domain 4: Code Maintenance & Mechanical Transforms
15. `pure-unit-tests` — pure Python/JS function -> passing edge-case unit test suite verified by `pytest`/`unittest`
16. `docstring-sync` — function signature + body -> accurate Google/NumPy/JSDoc docstring matching real params & return types
17. `regex-builder` — plain-English pattern spec + positive/negative examples -> tested regex passing all cases
18. `sql-query-gen` — SQLite schema + natural-language question -> read-only SQL query executed and verified on sample DB
19. `config-migrate` — JSON / YAML / TOML / `.env` config -> lossless format conversion verified by round-trip parse

### Domain 5: Personal Finance, Files & Calendar
20. `expense-categorize` — bank CSV export rows -> budget categories + tax-deductible flags reconciled to statement total
21. `calendar-ics` — natural-language event invite / email -> valid RFC 5545 `.ics` file verified by parser
22. `file-rename-plan` — messy Downloads/photo filenames -> deterministic rename manifest (`old -> new`) with collision checks
23. `subscription-audit` — recurring transaction list -> active subscriptions, monthly/annualized burn, renewal dates

### Domain 6: Content, Docs & Knowledge Ops
24. `transcript-chapters` — timestamped video/podcast transcript -> YouTube/podcast chapter markers + 1-line summaries
25. `faq-from-docs` — technical doc/README -> grounded Q&A pairs where every answer cites an exact section
26. `release-post` — verified changelog -> concise social post / newsletter blurb within strict character limits
27. `glossary-extract` — domain document -> alphabetical glossary of defined acronyms & terms grounded in source text

### Domain 7: Sysadmin, DevOps & Local Ops
28. `cron-builder` — plain-English schedule -> validated 5-field cron expression + next 5 verified fire timestamps
29. `dockerfile-audit` — Dockerfile -> deterministic security/bloat checklist findings + concrete patch suggestions
30. `env-example-sync` — `.env` / code `os.environ` references -> sanitized `.env.example` with zero leaked secret values

### Domain 8: Proven Sibling Domain Benchmarks (Cross-Linked)
31. `parametric-3d-part` — natural-language 3D part request -> verified printable STL (proven in [`Students-of-Local/smoothstone`](https://github.com/Students-of-Local/smoothstone))
32. `short-documentary` — real-person bio request -> verified vertical mini-documentary (explored in [`Students-of-Local/plutarch`](https://github.com/Students-of-Local/plutarch))

---

## 4. Tracking the Hypothesis Over Time

The hypothesis is falsifiable. As we distill tasks across all 8 domains:

- **What confirms the hypothesis:** A steadily growing percentage of the 32 tasks reaching **0 failures** on `LFM3-1.7B` (and peer <= 3B models) on blind held-out sets, with measurable gains over bare baselines.
- **What refines or falsifies parts of it:** Any task where even after structured `skill-distill` iterations and a clean runtime checker, a <= 3B model still plateaus below 100%. We record those negative results honestly as open limits rather than hiding them — knowing the *exact* ceiling of 1.7B–3B models is half the research.
