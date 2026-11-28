---
name: branch-name-gen
description: "Generate a valid kebab-case git branch slug from a ticket ID and issue title"
---

# branch-name-gen

- **Standard:** Git git-check-ref-format(1) (Git 2.47) — https://git-scm.com/docs/git-check-ref-format
- **Promoted from:** `registry/tasks.json` row `branch-name-gen` (`f2f04a7b`)
- **Certification variant:** `structured`
- **Checker:** `families/branch-name-gen/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `prefix`
- `ticket_id`
- `title`
- `max_length`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `git_branch_slug`, also dispatched by [`toolkits/script-runner/run.py`](../../toolkits/script-runner/run.py)). In production, run `families/_detector.py` first, then execute the toolkit directly.

## Scope

Build a standardized kebab-case git branch name `<prefix>/<ticket>-<slug>` obeying `git-check-ref-format(1)` and truncating cleanly at `max_length` without trailing hyphens.
