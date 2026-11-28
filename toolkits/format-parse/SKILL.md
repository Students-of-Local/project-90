---
name: toolkit-format-parse
description: "Deterministic IPv6, CIDR, URL, UUID, MAC, IDNA, BCP 47, JWT, JSON Schema/Patch/Merge, SemVer, CSV, CSS color, ISO 6709, Git branch slug, GFM TOC, and JSON/YAML/TOML config migration operations across 19 families."
---

# Protocol, Network & Data-Format Calculator Toolkit

## Role of the Model (Routing Only)

These **19 operations** are 100% deterministically solvable by code (`llm_needed: false`).
Do **not** compute these in prose. Either dispatch via the bundled `toolkits/script-runner/` skill or emit:
`{"op": "<operation_name>", "args": { ... }}` (or v2 send-back if any required input is absent).

## Operations (19)

| Operation (`op`) | Family | Required `args` Fields |
| --- | --- | --- |
| `ipv6_canonical` | `ipv6-canonical-text` | `ipv6_text`, `format_profile` |
| `cidr_subnet_calc` | `cidr-subnet-calc` | `cidr`, `ip_version` |
| `url_normalize` | `url-normalize` | `url`, `normalization_level` |
| `url_reference_resolve` | `url-reference-resolve` | `base_uri`, `reference` |
| `uuid_inspect` | `uuid-inspect` | `uuid_text`, `timestamp_format` |
| `mac_eui48_normalize` | `mac-eui48-normalize` | `mac_text`, `canonical_style` |
| `idna_to_ascii` | `idna-to-ascii` | `domain`, `uts46_mode` |
| `bcp47_canonicalize` | `bcp47-tag-canonicalize` | `tag_text`, `canonical_form` |
| `jwt_decode_claims` | `jwt-decode-claims` | `jwt`, `verify_signature` |
| `json_schema_validate` | `json-schema-validate-report` | `schema`, `instance` |
| `json_patch_diff` | `json-patch-diff` | `before`, `after` |
| `json_merge_patch` | `json-merge-patch` | `before`, `after` |
| `semver_sort` | `semver-precedence-sort` | `versions`, `order` |
| `csv_rfc4180_serialize` | `csv-rfc4180-serialize` | `columns`, `records` |
| `css_color_convert` | `css-color-convert` | `color_text`, `target_space` |
| `iso6709_coord_convert` | `iso6709-coord-convert` | `coord_text`, `precision_dp` |
| `git_branch_slug` | `branch-name-gen` | `ticket_id`, `issue_title`, `branch_type` |
| `markdown_toc_gen` | `markdown-toc-gen` | `markdown`, `max_depth` |
| `config_migrate` | `config-migrate` | `source_format`, `target_format`, `content` |

## Setup & CLI

```sh
./toolkits/setup.sh
.venv/bin/python toolkits/format-parse/calc.py --list-ops
.venv/bin/python toolkits/format-parse/calc.py --call '{"op": "ipv6_canonical", "args": {}}'
```
