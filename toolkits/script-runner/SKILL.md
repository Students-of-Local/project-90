---
name: script-runner
description: "Single bundled deterministic script-runner skill covering all 40 scriptable P90 families across 4 toolkits with binary run/decline routing."
---

# Project 90 Script-Runner Skill (40 Scriptable Families)

Use this single skill to decide whether an incoming messy or structured task can be solved deterministically by a P90 calculator script, or must be declined so a specialized model skill handles it.

## Setup

```sh
./toolkits/script-runner/setup.sh
```

Catalog of all 40 deterministic operations: [`toolkits/script-runner/catalog.json`](catalog.json).
Dispatcher: `python3 toolkits/script-runner/run.py exec --op <op_id> --args '<json>'`.

## Binary Routing Contract

You are given:
1. A candidate shortlist retrieved from `catalog.json` (each with `id`, `title`, `required_inputs`, and `description`).
2. One incoming task input.

Return **ONLY** one JSON object (no markdown fences, no commentary) in one of two shapes:

### 1. Run a deterministic script (ONLY when the task matches one candidate op cleanly)

```json
{"decision": "run", "op": "<exact_op_id_from_candidates>", "args": {"<required_input>": "<value>"}}
```

Rules for `"run"`:
- `op` MUST be an exact `id` from the candidate list.
- Populate every `required_input` you find in the input. If a required input is genuinely absent from the input text, set its value to `null` (the detector-first gate in `run.py` will emit the exact v2 `needs_more_data` send-back).
- Never invent missing values, dates, country codes, or identifiers.

### 2. Decline (hand off to a model skill)

```json
{"decision": "decline", "reason": "<short>"}
```

Rules for `"decline"`:
- ALWAYS decline if no candidate op solves the exact task (e.g. clinical FHIR extraction, remittance posting, natural-language cron/date/duration parsing, receipt split-bill reasoning, MARC21/BibTeX/OpenAPI/SPDX/Incoterms prose extraction, email address extraction from signatures, country/currency/phone normalization from messy prose).
- When in doubt, decline rather than forcing the wrong script. A false accept wastes execution and corrupts output.

## Covered Toolkits (40 Operations, 4 Toolkits)

- `check-digits` (10 ops): GTIN, IBAN, ISBN, ISIN, ISSN, LEI, ICAO 9303 MRZ, NPI, PAN Luhn, VIN
- `datetime` (5 ops): IMF-fixdate, iCalendar RRULE, ISO week date, RFC 3339 repair, IANA TZ to UTC
- `format-parse` (19 ops): BCP 47, CIDR, CSS color, CSV RFC 4180, IDNA, IPv6, ISO 6709, JSON Merge Patch, JSON Patch diff, JSON Schema report, JWT claims, MAC EUI-48, SemVer sort, URL normalize, URL resolve, UUID inspect, Git branch slug, Markdown TOC, JSON/YAML/TOML config migrate
- `codes-lookup` (6 ops): 49 CFR Hazmat HMT, USITC HTS, ICD-10-CM, FDA NDC 10-to-11, FDA nutrition rounding, budget variance
