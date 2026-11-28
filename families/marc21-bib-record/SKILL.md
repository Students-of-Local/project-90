---
name: marc21-bib-record
description: "Encode title-page metadata into MARC 21 bibliographic fields (020/100/245/250/264/300)"
---

# marc21-bib-record

- **Standard:** MARC 21 Format for Bibliographic Data (Library of Congress) (LoC MARC 21 Bibliographic (verified 2026-11-28)) — https://www.loc.gov/marc/bibliographic/
- **Certification variant:** `messy`
- **Checker:** `families/marc21-bib-record/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `title_page_text`
- `language_code`

## Model Role

Extracting author, title, edition, imprint, extent, and ISBN from unstructured title-page and colophon prose before deterministic MARC 21 indicator validation.

## Scope

Convert book title-page transcription prose (with declared ISO 639-2 language code) into MARC 21 mnemonic (.mrk) fields 020, 100 (ind1=1), 245 (ind1=1, ind2=nonfiling character count by language per LoC Appendix E), 250, 264 (ind2=1), and 300. Verified with pymarc ISO 2709 round-trip.
