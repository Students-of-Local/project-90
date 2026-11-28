---
name: markdown-toc-gen
description: "Generate a nested GitHub Flavored Markdown Table of Contents with exact heading anchor slugs"
---

# markdown-toc-gen

- **Standard:** GitHub Flavored Markdown (GFM) 0.29 Heading Anchor Slugs — https://github.github.com/gfm/
- **Promoted from:** `registry/tasks.json` row `markdown-toc-gen` (`f2f04a7b`)
- **Certification variant:** `structured`
- **Checker:** `families/markdown-toc-gen/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `markdown`
- `max_depth`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `markdown_toc_gen`, also dispatched by [`toolkits/script-runner/run.py`](../../toolkits/script-runner/run.py)). In production, run `families/_detector.py` first, then execute the toolkit directly.

## Scope

Extract ATX headings up to `max_depth` outside fenced code blocks and emit a nested Markdown bullet TOC with deduplicated GitHub heading anchor slugs (`#slug`, `#slug-1`, ...).
