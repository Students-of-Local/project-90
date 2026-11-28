---
name: bibtex-from-crossref
description: "Convert formatted academic citation strings into verified BibTeX entries"
---

# bibtex-from-crossref

- **Standard:** BibTeX (Patashnik btxdoc) + ACM Reference Format (btxdoc; bibtexparser==2.1.0; Crossref REST API (2026-11-28)) — https://ctan.org/pkg/bibtex
- **Certification variant:** `messy`
- **Checker:** `families/bibtex-from-crossref/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `citation_text`
- `entry_type`

## Model Role

Segments multi-author APA and ACM citation prose (titles, proceedings venues, volume/pages, DOIs) into valid BibTeX.

## Scope

Parse APA and ACM-style formatted citations rendered from real Crossref works into valid @article/@inproceedings BibTeX entries verified by bibtexparser + exact DOI, year, normalized title/venue, and author family names (cite key not graded).
