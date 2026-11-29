# Project 90 ACM Paper Skeleton (`acmart` `sigconf`)

This directory contains the LaTeX skeleton (`paper/main.tex` + `paper/sections/*.tex`) and deterministic table generator (`paper/scripts/make_tables.py`) for Donovan Baney to flesh out into prose.

## Design Rules

- **No hand-typed numbers in `.tex`:** Every empirical table in `paper/generated/*.tex` is generated strictly from checked-in JSON artifacts under `results/` and `registry/catalog-index-stats.json` by running `python3 paper/scripts/make_tables.py`.
- **Prose ownership:** Every section under `paper/sections/` contains `% TODO(Donovan)` markers and structured bullet scaffolding only (with Donovan's verbatim Nov 28 2026 North Star quote in `sections/problem-statement.tex`).
- **Verified citations only:** Every BibTeX entry in `paper/references.bib` is verified against its source URL or Crossref DOI record in `paper/CITATIONS-VERIFIED.md`.

## Regenerating Tables & Building PDF

```sh
# 1. Regenerate LaTeX tables from results/
python3 paper/scripts/make_tables.py

# 2. Compile PDF (requires TeX Live with acmart + latexmk)
cd paper && latexmk -pdf main.tex
```

## Build Status on `parish1` (2026-11-28)

- `latexmk` and `pdflatex` (TeX Live / `acmart`) are **not installed** on `parish1` (`which latexmk pdflatex` returned empty). Per instructions, no system TeX packages were installed; `paper/scripts/make_tables.py` was executed and its generated `.tex` files were verified syntactically.
- Build artifacts (`*.pdf`, `*.aux`, `*.log`, `*.bbl`, etc.) are listed in `.gitignore`.
