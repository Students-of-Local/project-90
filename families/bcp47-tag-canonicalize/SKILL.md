---
name: bcp47-tag-canonicalize
description: "Canonicalize BCP 47 language tags against IANA Subtag Registry"
---

# bcp47-tag-canonicalize

- **Standard:** BCP 47 / RFC 5646 Tags for Identifying Languages (RFC 5646; IANA Registry File-Date 2026-11-18) — https://www.rfc-editor.org/rfc/rfc5646
- **Certification variant:** `structured`
- **Checker:** `families/bcp47-tag-canonicalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `tag_text`
- `canonical_form`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `bcp47_canonicalize`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "bcp47_canonicalize", "args": {...}}`).

## Scope

Normalize messy language tags (underscores, case, deprecated subtags, grandfathered tags, extlangs, unsorted extension singletons) per RFC 5646 §2.1.1 & §4.5 and IANA Registry (File-Date 2026-11-18).
