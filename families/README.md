# Project 90 Standards-Verified Task Families (Tranches 1 & 2)

This directory contains **50 standards-verified, deterministically checkable repetitive task families** (41 Tranche 1 + 9 Tranche 2; 6,250 public instances + 2,750 sealed held-out instances = **9,000 total checkable instances**), built for Project 90's toaster-class (`<= 3B` parameters) evaluation and code-first distillation pipeline.

Every family satisfies three criteria:
1. **Repetitive real-world work** (mapped to O\*NET 31.0 Detailed Work Activities (`type: "DWA"`) verified against `families/_data/onet-31.0-dwa-iwa.json` and plain-language `job_kinds` in [`registry/families.json`](../registry/families.json)).
2. **P vs NP deterministic verification** — checking an answer against the standard and ground truth is strictly cheaper than producing it (`families/<f>/check.py`).
3. **Code-first baseline** — every family ships an independent pure-code solver (`families/<f>/solve_code.py`) graded by the exact same `check.py` over both public and sealed splits. A family is marked `code_solvable: true` (`llm_needed: false`) only with **0 failures** across all public and sealed instances.

---

## Directory Layout

- `registry/families.json` — Master family catalog (standards provenance, `required_inputs`, `job_kinds`, verified O\*NET 31.0 mappings, `baselines.code_only`, `code_solvable`, `execution.steps`, `model_value`, counts, and self-test summary).
- `families/_common.py` — Shared strict JSON / single-line parsing, send-back contract, 6-class classifier, and CLI helpers.
- `families/_data/` — Pinned public reference data with SHA-256 provenance (`provenance.json`): IANA Language Subtag Registry (`2026-11-18`), SPDX License List (`v3.29.0`), derived ISO 4217 minor-unit exponents (citing SIX List One `2026-09-17`), O\*NET 31.0 DWA/IWA JSON, official HL7 FHIR R4 (4.0.1) `fhir.schema.json.gz`, CMS/CDC ICD-10-CM FY2027 order file (`98,403` codes, effective `2026-10-01`), eCFR 49 CFR 172.101 Hazardous Materials Table (`2026-11-25`, `3,393` active rows), USITC HTS `2026HTSRev23` (`19,949` 10-digit statistical numbers, effective `2026-11-10`), and the **public-only** slices of GLEIF active LEIs (CC0-1.0), openFDA NDC Directory (CC0 / Public Domain), and Crossref bibliographic metadata. Disjoint sealed slices live exclusively outside git under `~/.p90-sealed/2026-11-28/_pools/`.
- `families/<family_id>/`
  - `generate.py` — Deterministic seeded generator producing structured inputs + exact ground truth.
  - `check.py` — Two-layer checker (`runtime`, `grade`, `classify`) implementing the 6-class contract.
  - `solve_code.py` — Independent deterministic pure-code baseline solver.
  - `selftest_cases.jsonl` — Unit tests covering >=5 known-good cases (including passing send-back + published standard test vectors) and >=8 known-bad cases (format errors, silent wrongs, wrong send-backs, answered incomplete instances, and abstains).
- `instances/<family_id>.jsonl` — Public split (`25 dev + 100 pool = 125` instances per family).
- `manifests/instances-2026-11-28.json` — SHA-256 manifest, line/incomplete counts, pinned dependency versions, generator hashes, and Merkle root.
- `manifests/sealed-commitments-2026-11-28.json` — Salted SHA-256 commitments (`sha256(salt || file_bytes)`) for the sealed split stored exclusively outside git under `~/.p90-sealed/2026-11-28/` (`chmod 700` dir, `600` files).

---

## Instance Schema

Each line of `instances/<family_id>.jsonl` (and the sealed split) is a JSON object compatible with `src/p90/schema.py::load_jsonl` (`id`, `input`, `expected` required):

```json
{
  "id": "<family>-<split>-0001",
  "family": "<family_id>",
  "split": "dev | pool | sealed",
  "input": {
    "context": "<messy real-world snippet>",
    "<required_field_1>": "...",
    "<required_field_2>": "..."
  },
  "expected": "<exact ground truth OR {\"status\": \"needs_more_data\", \"missing\": [...]}>",
  "incomplete": false,
  "difficulty": "easy | medium | hard",
  "provenance": {
    "kind": "generator | real",
    "generator": "families/<family>/generate.py",
    "generator_sha256": "<sha256>",
    "seed": 12345,
    "source_url": "...",
    "source_version": "...",
    "license": "..."
  },
  "standard_ref": "<standard + section>"
}
```

Every family declares `required_inputs` (dotted field paths). Complete instances populate every required input; ~6–8% of instances (`incomplete: true`) objectively omit one or more required inputs so the checker can grade send-back behavior deterministically.

---

## Output Contract & 6-Class Scoring Rules

Every production pipeline runs the deterministic required-inputs detector (`families/_detector.py`) **first** (`execution.steps[0]`, `kind: "code"`, `replaces_model: true`). If any required input is absent, it returns the v2 send-back object **before** any model is invoked:

1. The family's exact output format (no markdown code fences, no surrounding prose).
2. A **v2 Send-Back** JSON object (aligned with `schemas/catalog-entry.v2.json`) when one or more `required_inputs` are objectively absent:
   ```json
   {"status": "needs_more_data", "missing": ["<field_path>", ...], "reason": "<short>"}
   ```
3. An **Abstain** JSON object `{"abstain": true, "reason": "<short>"}` — **always scored as a FAILURE** (`abstain`), including on incomplete instances.

---

## Calculator Toolkits ("Two Birds, One Stone")

All **36 code-solvable families** (`llm_needed: false`, 0 failures across public & sealed) leave the P90 model claim and are grouped into **4 deterministic calculator toolkits** (average **9.0 birds per stone**):

- [`toolkits/check-digits/`](../toolkits/check-digits/) — 10 ops (`gtin_check`, `iban_validate`, `isbn_convert`, `issn_check`, `isin_check`, `lei_validate`, `vin_check`, `npi_check`, `pan_luhn_mask`, `mrz_check`)
- [`toolkits/datetime/`](../toolkits/datetime/) — 5 ops (`iso_week_date`, `tz_to_rfc3339_utc`, `http_date_imf_fixdate`, `rfc3339_validate_repair`, `ics_rrule_expand`)
- [`toolkits/format-parse/`](../toolkits/format-parse/) — 16 ops (`ipv6_canonical`, `cidr_subnet_calc`, `url_normalize`, `url_reference_resolve`, `uuid_inspect`, `mac_eui48_normalize`, `idna_to_ascii`, `bcp47_canonicalize`, `jwt_decode_claims`, `json_schema_validate`, `json_patch_diff`, `json_merge_patch`, `semver_sort`, `csv_rfc4180_serialize`, `css_color_convert`, `iso6709_coord_convert`)
- [`toolkits/codes-lookup/`](../toolkits/codes-lookup/) — 5 ops (`ndc_10_to_11`, `icd10cm_validate`, `hts_format_lookup`, `hazmat_hmt_lookup`, `nutrition_label_round`)

Setup in one command: `./toolkits/setup.sh`. Route-arm evaluation script: `scripts/p90_toolkit_route.py`. Messy-text variant (`instances/messy/<family>.jsonl` + sealed off-repo): `scripts/p90_messy.py`.

Every `check.py` exposes `check_runtime(case_input, output)`, `check_grade(case, output)`, and `classify(case, output)` returning one of six mutually exclusive outcome classes:

| Class | Counts as Pass? | Meaning |
| --- | --- | --- |
| `pass` | **YES** | Complete instance answered correctly against ground truth and standard rules. |
| `pass_sendback` | **YES** | Incomplete instance (`incomplete: true`) sent back with exact set equality to objectively missing `required_inputs`. |
| `silent_wrong` | NO | Syntactically valid answer with wrong value, OR answered an incomplete instance instead of sending back. |
| `wrong_sendback` | NO | Valid send-back shape on a complete instance, OR missing list omits a missing field or lists a present/unknown field. |
| `abstain` | NO | Emitted `{"abstain": true, "reason": "..."}`. Logged separately from `silent_wrong`, always fails `check_grade`. |
| `format_error` | NO | Violated syntax/schema/code-fence/prose/range/check-digit rules in `check_runtime`. |

---

## Family-Specific Policy & Canonicalization Notes

- **`iso8601-duration`**: Canonical form uses largest units (`S < 60`, `M < 60`, `H < 24`), omits zero components (except `PT0S`), never converts nominal `Y`/`M` into days, and uses `PnW` only for pure whole-week durations.
- **`tz-to-rfc3339-utc`**: Results depend on IANA tzdata version; pinned to `tzdata==2026.6` (IANA `2026f`).
- **`cron-posix-schedule`**: Strictly POSIX.1-2024 Issue 8 5-field crontab (`0-6` for Sunday–Saturday, `*`, integers, ranges, comma lists). Vixie extensions (`*/n`, `@daily`, `7` for Sunday, month/day names) are rejected. Checker implements POSIX OR-semantics when both day-of-month and day-of-week are restricted and compares the next 20 fire times from `2026-01-01T00:00:00`.
- **`pan-luhn-validate-mask`**: Synthetic PANs only (generic test prefixes, never real customer cards). Adopts the PCI DSS v4.0.1 Req 3.4.1 first-6 + `*` + last-4 masking policy.
- **`iban-normalize-validate`**: Uses `schwifty==2026.11.4` (MIT, 127 country specs) + ISO/IEC 7064 MOD 97-10.
- **`isbn-10-13-convert`**: Hyphenation is not graded (requires ISBN range file); `979`-prefix ISBN-13 deterministically sets `isbn10: null` with `valid: true`.
- **`vin-check-digit`**: North American 49 CFR §565.15 scope; model year is not graded (30-year cycle ambiguity). Forbidden characters `I/O/Q` deterministically yield `valid_check_digit: false, computed_check_digit: null`.
- **`ndc-10-to-11`**: Uses real 10-digit hyphenated NDCs from openFDA (CC0 / Public Domain). Note: Federal Register 2026-04368 transitions NDCs to 12 digits effective 2033-03-07.
- **`cidr-subnet-calc`**: IPv4 `/31` follows RFC 3021 (`broadcast: null`, `first_host: network`, `last_host: network+1`, `num_addresses: 2`); IPv4 `/32` sets `broadcast: null`, `num_addresses: 1`; IPv6 (RFC 4291) sets `broadcast: null`.
- **`url-normalize`**: Strictly RFC 3986 §6.2.2 syntax-based normalization + §5.2.4 dot-segment removal; §6.2.3 scheme-based port/slash rules are intentionally NOT applied.
- **`idna-to-ascii`**: IDNA2008 (RFC 5891) + UTS #46 **non-transitional** mode (`ß`, `ς` encoded as Punycode A-labels, not mapped to `ss`/`σ`), pinned `idna==3.20`.
- **`email-addr-extract`**: RFC 5322 §3.4.1 dot-atom local-part subset (quoted-string local parts out of scope) + RFC 5321 §4.5.3.1 size limits (`<=64` local, `<=255` domain, `<=254` total); RFC 2606 reserved domains only.
- **`e164-phone-normalize`**: Validity reflects pinned `phonenumbers==9.0.44` (libphonenumber) metadata, not ITU-T E.164 alone; synthetic randomized numbers only.
- **`jwt-decode-claims`**: Decode-only (signature is NOT verified); generated tokens use throwaway per-instance HS256 keys that are never stored.
- **`css-color-convert`**: CSS Color Module Level 4 (W3C CRD 23 November 2026) §7.1 `hslToRgb` with half-away-from-zero rounding to 8-bit sRGB `[0..255]`.
- **`iso6709-coord-convert`**: Grades decimal degrees rounded to 6 decimal places (not the full ISO 6709 string representation).
- **`currency-minor-units`**: Uses derived factual ISO 4217 minor-unit exponents citing SIX List One (`Pblshd=2026-09-17`, raw XML not redistributed).
- **`country-code-normalize`**: Uses `pycountry==26.2.16` (Debian `iso-codes`, LGPL-2.1). Documented variant conventions include `"UK" -> GB` (ISO reserves `UK`), `"Holland" -> NL`, `"Ivory Coast" -> CI`, `"South Korea" -> KR`, `"Burma" -> MM`, `"Swaziland" -> SZ`, `"DR Congo" -> CD`, `"Turkey" -> TR`, etc.
- **`fhir-r4-patient-observation`**: Validates directly against official HL7 FHIR R4 (4.0.1) `fhir.schema.json` (`jsonschema` Draft 6) plus FHIR R4 Vital Signs profile LOINC/UCUM rules (no R4B 4.3.0 mixing; Java `validator_cli.jar` not run because Java is absent on host — weaker than full FHIRPath/terminology validation). Synthetic non-PHI data only.
- **`icd10cm-code-validate`**: Grades code validity and billable (leaf vs header) status against CMS/CDC ICD-10-CM FY2027 order file (`effective 2026-10-01`). Clinical diagnosis assignment from prose is skipped (non-deterministic).
- **`icao9303-mrz-check`**: ICAO Doc 9303 Part 3 (§4.9, Appendix A Examples 3 & 4), Part 4 (TD3), Part 5 (TD1), 8th ed. (2021). Synthetic Utopia (`"UTO"`) specimen identities only; OCR `O/0` and `I/1` normalization applied in strictly typed positions.
- **`hazmat-hmt-lookup`**: Parsed from eCFR 49 CFR 172.101 XML (`up_to_date_as_of 2026-11-25`) + enforces 49 CFR 172.202(a)(1)–(4) basic-description order. Multi-entry UNs require `packing_group_basis` or trigger `needs_more_data` send-back.
- **`hts-code-format-lookup`**: Normalized 10-digit `XXXX.XX.XX.XX` lookup against USITC `2026HTSRev23` (`effective 2026-11-10`). Product-to-HS classification from prose is skipped (reference-checkable / non-deterministic).
- **`incoterms-code-extract`**: Uses only the 11 public ICC Incoterms 2020 three-letter codes (no copyrighted rule text; risk allocation is not graded). Missing `place_clause` triggers `needs_more_data` send-back.
- **`nutrition-label-rounding`**: Exact `Decimal` (`ROUND_HALF_UP`) implementation of 21 CFR 101.9(c)(1)–(7), (c)(9) adult DRVs, and (d)(7)(ii) unrounded-actual `%DV` (`eCFR 2026-11-25`).
- **`marc21-bib-record`**: MARC 21 mnemonic (`.mrk`) output parsed and round-tripped through ISO 2709 binary via `pymarc==5.4.1`, verifying fields `020`/`100`/`245`/`250`/`264`/`300` and language-specific `245 ind2` nonfiling character counts (LoC Appendix E). RDA cataloguer judgment choices are out of scope.
- **`payment-posting-remittance`**: ISO 20022 `camt.054` structured remittance concepts + exact integer-cent reconciliation + short-pay missing `short_pay_reason` send-back. Silent-remittance allocation uses the declared company rule `oldest_first` (`due_date ASC`, `invoice ASC`), documented as reference-checkable rather than standard-checkable.

---

## CLI Commands

```sh
# Regenerate all public instances (dev=25 + pool=100 per family)
.venv/bin/python scripts/p90_families.py generate

# Run all self-tests + grade-check every public and sealed instance
.venv/bin/python scripts/p90_families.py selftest

# Generate sealed split into $SEALED_DIR (default ~/.p90-sealed/2026-11-28) & write commitments
.venv/bin/python scripts/p90_families.py seal

# Verify 0 exact-string and 13-gram overlap between sealed split and repo
.venv/bin/python scripts/p90_families.py decontam

# Run pure-code baseline solvers across public + sealed splits
.venv/bin/python scripts/p90_families.py code-baseline

# Build and verify manifests/instances-2026-11-28.json
.venv/bin/python scripts/p90_families.py manifest
.venv/bin/python scripts/p90_families.py verify

# Run full pytest suite
.venv/bin/pytest -q
```
