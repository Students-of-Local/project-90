# V4 master pack alignment and Wave 4 gap map

Date: 2026-12-13
Source: `research/P90-MASTER-PACK-V4.json` (schema 4.0.0, 60 blueprint skills, 12 domains, 4 pipelines)
Scope: read-only comparison against `skills/`, `results/*/p90-cert.json`, `docs/SCOREBOARD.md`, `scripts/`, and `src/p90/`. No files under `skills/`, `src/`, or `registry/` were changed.

## Bottom line

- The pack is greenfield, not a rename. All 60 `legacy_script_ref` paths and all 60 `script_entrypoint` paths are absent. We have 3 of 60 blueprint capabilities at **Certified** level, 11 at **Dev-Ready**, 5 partial, and 41 **Missing**.
- 22 local skills carry a 0-failure `p90-cert.json` (>=30 blind trials, all on `LFM3-1.7B` Q4_K_M). Only 4 map to the v4 60: `invoice-extract`, `conventional-commit`, `chart-builder`, `crm-lead-qualify`. The other 18 are O*NET shards and local engines.
- `docs/SCOREBOARD.md` is stale. It reports 18 certified; the checked-in cert files show 22. Regenerate before quoting any number.
- None of the 4 composed pipelines is runnable end to end today. Pipeline 1 is closest (3 of 5 steps exist, one only for text invoices).
- Wave 4 (10 builds) lifts share-weighted built coverage from about 27% to about 43%. It does not reach 90%. The remaining 31 skills plus specialist lanes plus pipeline glue are Waves 5 to 7.

## 1. Status definitions

| Status | Meaning |
| --- | --- |
| **Certified** | `results/<skill>/p90-cert.json` has `certified: true`, `distilled_failures: 0`, and `distilled_total >= 30`. |
| **Dev-Ready** | Full package exists: `SKILL.md`, `manifest.json`, `scripts/check.py` with failure-mode tests, `evals/dev.jsonl`, `evals/heldout.jsonl >= 15`. No certification evidence yet. |
| **Built-Needs-Tuning** | Something exists, but the v4 capability is partial or the split is unusable (for example `dataset-query` has 0 held-out cases). |
| **Missing** | No skill covers the v4 capability. A general skill may be reusable, but it is not this skill. |

A row's status grades **coverage of the v4 capability**, not the mapped local skill's own certification. One certified local skill can cover only part of a v4 row.

## 2. Domain summary

Weights are the pack's `repetitive_task_share_estimate`. They sum to 108, not 100 (pack defect, see section 8). Coverage is built-or-better, with partial rows counted as half.

| # | v4 domain | Weight | Skills | Cert | Dev | Tune | Missing | Covered fraction |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Finance, tax, law, accounting | 15% | 6 | 0 | 0 | 0 | 6 | 0% |
| 2 | Spreadsheets, CSV, ETL, databases | 14% | 6 | 0 | 3 | 1 | 2 | 58% |
| 3 | Documents, PDF, OCR, publishing | 12% | 5 | 1 | 0 | 1 | 3 | 30% |
| 4 | Email, calendar, messaging, meetings | 12% | 6 | 0 | 1 | 1 | 4 | 25% |
| 5 | Filesystem, OS, backups, admin | 7% | 4 | 0 | 1 | 1 | 2 | 38% |
| 6 | Web scraping, research, monitoring | 9% | 5 | 0 | 0 | 0 | 5 | 0% |
| 7 | Software, DevOps, git, QA | 11% | 6 | 1 | 1 | 1 | 3 | 42% |
| 8 | Media, image, audio, video, diagrams | 7% | 6 | 1 | 0 | 0 | 5 | 17% |
| 9 | Business ops, CRM, ecommerce, support | 7% | 4 | 0 | 2 | 0 | 2 | 50% |
| 10 | Personal productivity, study, health, home | 5% | 4 | 0 | 0 | 0 | 4 | 0% |
| 11 | Text, data formatting, conversion, i18n | 3% | 4 | 0 | 2 | 0 | 2 | 50% |
| 12 | Browser and portal automation | 6% | 4 | 0 | 1 | 0 | 3 | 25% |
| | **Total** | **108%** | **60** | **3** | **11** | **5** | **41** | **27%** |

## 3. Full 60-skill map

### Domain 1: finance, tax, law, accounting (15%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 1 | `us_federal_tax_estimator` | high | `business-formula-calc`, `formula-calc-engine` (primitives only) | **Missing** | Pinned 2026/2027 brackets, FICA caps, Decimal, invariant `effective_rate <= marginal_rate`. |
| 2 | `us_state_and_local_tax_router` | high | none | **Missing** | 50-state table plus local PSD; escalate multi-state and treaty cases. |
| 3 | `sales_tax_and_nexus_checker` | medium_high | none | **Missing** | Address/ZIP rate lookup plus economic nexus thresholds by state. |
| 4 | `quarterly_estimated_tax_scheduler` | medium | `datetime-normalize` (date only) | **Missing** | Safe harbor 90/100/110% rules, four due dates, `.ics` output. |
| 5 | `loan_debt_and_retirement_modeler` | high | `formula-calc-engine` (single value) | **Missing** | Amortization schedule, payoff ordering, retirement projection workbook. |
| 6 | `primary_law_and_global_rate_fetcher` | medium | `doc-find` (search only) | **Missing** | Primary-source fetch with URL, timestamp, SHA-256; verify, do not summarize. |

### Domain 2: spreadsheets, CSV, ETL, databases (14%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 7 | `csv_bank_and_table_normalizer` | very_high | `csv-table-normalize` | **Dev-Ready** | Add bank header alias map, `rejected_rows.csv`, then certify. |
| 8 | `txn_rule_and_enum_categorizer` | very_high | `omni-filter-triage`, `policy-rule-audit` (adjacent) | **Missing** | Regex first, closed enum only on leftovers, emit merchant rule updates. |
| 9 | `live_formula_excel_workbook_builder` | very_high | `spreadsheet-builder` + `spreadsheet-formula-build` | **Dev-Ready** | Add 5-tab template and `Audit_Provenance`; assert formulas, not cached values. |
| 10 | `html_ocr_table_to_verified_excel` | very_high | `table-format-convert`, `spreadsheet-builder` (no OCR) | **Missing** | lxml grid unroll, Decimal `subtotal + tax == total`, checksum report. |
| 11 | `duckdb_csv_sql_analyst` | high | `dataset-query` + `sql-schema-transform` | **Built-Needs-Tuning** | `dataset-query` has 0 held-out rows. Add SELECT-only guard tests and 30 blind cases. |
| 12 | `tabular_diff_and_reconciler` | high | `record-match-reconcile`, `record-reconcile-diff` | **Dev-Ready** | Add xlsx/parquet readers, then certify. |

### Domain 3: documents, PDF, OCR, publishing (12%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 13 | `sota_ocr_pdf_and_image_parser` | very_high | `d1-audio-image-router` (routing only) | **Missing** | PaddleOCR-VL-1.6 lane, Markdown plus `layout_blocks.json`. |
| 14 | `receipt_invoice_form_kie_extractor` | very_high | `invoice-extract` | **Certified** | Text PDFs only. Add GLM-OCR image path and KIE schema. |
| 15 | `pdf_batch_ops_and_form_filler` | high | none | **Missing** | pypdf/qpdf merge, split, rotate, redact; AcroForm fill; ops manifest. |
| 16 | `typst_report_invoice_resume_builder` | high | `doc-template-generate` (Markdown only) | **Missing** | Typst CLI, `.typ` source plus PDF, no HTML round trip. |
| 17 | `universal_pandoc_and_office_mail_merge` | high | `doc-template-generate` | **Built-Needs-Tuning** | Needs pandoc plus DOCX/PPTX template loop; current output is Markdown. |

### Domain 4: email, calendar, messaging, meetings (12%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 18 | `email_sieve_and_gmail_filter_compiler` | very_high | none | **Missing** | RFC 5228 subset, Gmail filter XML, imapfilter; compile gate before apply. |
| 19 | `email_header_auth_and_inbox_triager` | very_high | `email-inbox-organize` | **Dev-Ready** | Add SPF/DKIM/DMARC parsing gate; keep the enum triage card. |
| 20 | `rfc8058_newsletter_audit_and_unsubscriber` | high | none | **Missing** | Human confirm, never auto-send; RFC 8058 one-click POST and audit log. |
| 21 | `email_attachment_to_ocr_ledger_router` | very_high | none | **Missing** | eml/mbox parse, attachment SHA-256, OCR lane, canonical ledger. |
| 22 | `meeting_transcript_to_action_items` | very_high | none | **Missing** | Quote-grounded owners and ISO due dates; never invent an owner. |
| 23 | `ics_calendar_timezone_and_reply_drafter` | high | `datetime-normalize` | **Built-Needs-Tuning** | Needs RFC 5545 writer, VTIMEZONE, free/busy, Drafts-only replies. |

### Domain 5: filesystem, OS, backups, admin (7%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 24 | `batch_file_renamer_and_organizer` | high | `file-organize-plan` | **Dev-Ready** | Add dry-run manifest and rollback script emitter, then certify. |
| 25 | `sha256_duplicate_file_auditor` | medium_high | `file-organize-plan` (hashes in plan) | **Built-Needs-Tuning** | Needs a real byte-exact scan and quarantine step, not plan-only. |
| 26 | `photo_media_exif_sorter` | medium | none | **Missing** | ExifTool JSON, capture date with mtime fallback, collision policy. |
| 27 | `backup_and_cron_health_auditor` | medium | none | **Missing** | restic/rclone snapshot age, launchd/systemd/cron schedule parse. |

### Domain 6: web scraping, research, monitoring (9%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 28 | `clean_webpage_to_markdown_archive` | very_high | `doc-find` (find only) | **Missing** | Trafilatura with Playwright fallback, provenance manifest. |
| 29 | `structured_table_and_selector_scraper` | high | none | **Missing** | CSS/XPath selectors, table to CSV, pagination. |
| 30 | `rss_and_webpage_change_monitor` | high | none | **Missing** | feedparser plus diff, dedupe by GUID and content hash. |
| 31 | `scholarly_citation_and_doi_verifier` | high | none | **Missing** | Crossref/OpenAlex/PubMed/arXiv, retraction check, BibTeX/CSL. |
| 32 | `wayback_and_dead_link_checker` | medium | none | **Missing** | HEAD/GET with backoff, Wayback CDX lookup, replacement CSV. |

### Domain 7: software, DevOps, git, QA (11%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 33 | `git_commit_pr_and_changelog_writer` | very_high | `conventional-commit`, `branch-name-gen` | **Certified** | Commit and branch only. PR body and changelog are still missing. |
| 34 | `deterministic_lint_format_codemod` | very_high | `code-diff-review` (review only) | **Missing** | ruff/biome/ast-grep runner, patch output, never silent rewrite. |
| 35 | `ci_log_root_cause_classifier` | high | `log-incident-timeline` | **Built-Needs-Tuning** | Timeline is not root cause. Add failure signature catalog and confidence. |
| 36 | `dependency_cve_and_secret_auditor` | high | `security-vuln-triage` | **Dev-Ready** | Add OSV-Scanner/pip-audit/gitleaks invocation and SARIF output. |
| 37 | `schema_to_boilerplate_and_test_stubber` | high | `schema-field-map` (mapping only) | **Missing** | datamodel-code-generator plus pytest stubs. |
| 38 | `github_issue_triager` | medium_high | none | **Missing** | gh CLI read, labels, duplicate search, repro checklist; draft-only writes. |

### Domain 8: media, image, audio, video, diagrams (7%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 39 | `image_to_editable_svg_and_dxf` | high | none | **Missing** | Unlimited-SVG plus VTracer, SSIM check, optional ezdxf export. |
| 40 | `programmatic_diagram_and_chart_renderer` | high | `chart-builder` | **Certified** | SVG charts only. Mermaid, D2, Graphviz, Vega-Lite are missing. |
| 41 | `sota_local_asr_transcribe_and_subtitle` | high | `d1-audio-image-router` (routing only) | **Missing** | Silero VAD plus Parakeet or WhisperX, SRT/VTT, diarization. |
| 42 | `local_tts_audio_narration_builder` | medium_high | none | **Missing** | Kokoro-82M, chunk timing, license allowlist. |
| 43 | `ffmpeg_batch_transcode_and_clip` | high | none | **Missing** | ffmpeg plus ffprobe, EBU R128, deterministic clip names. |
| 44 | `batch_image_resize_convert_strip_exif` | high | none | **Missing** | Pillow or libvips, WebP/AVIF, EXIF strip, alpha-on-white. |

### Domain 9: business ops, CRM, ecommerce, support (7%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 45 | `support_ticket_router_and_macro_drafter` | very_high | `omni-filter-triage` (adjacent) | **Missing** | Intent plus priority router, approved macros only, draft-only. |
| 46 | `payout_and_three_way_invoice_reconciler` | high | `record-match-reconcile` | **Dev-Ready** | Add payout/PO/receipt three-way matching and exceptions file. |
| 47 | `inventory_rop_and_eoq_calculator` | medium_high | `formula-calc-engine` (single value) | **Missing** | ROP, safety stock, EOQ, restock workbook. |
| 48 | `crm_contact_cleaner_and_contract_dates` | high | `crm-lead-qualify`, `contact-address-vcard` | **Dev-Ready** | Add E.164/RFC 5322 normalization and renewal `.ics`. |

### Domain 10: personal productivity, study, health, home (5%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 49 | `anki_apkg_flashcard_builder` | high | none | **Missing** | genanki, atomic cards, preview JSON. |
| 50 | `markdown_vault_frontmatter_normalizer` | high | none | **Missing** | YAML frontmatter, wikilink rewrite, dry-run plus rollback. |
| 51 | `recipe_scaler_grocery_and_macro_planner` | medium_high | none | **Missing** | pint scaling, USDA FDC macros, consolidated grocery list. |
| 52 | `subscription_bill_and_home_tracker` | medium_high | none | **Missing** | Recurrence detection, SQLite ledger, `.ics` reminders. |

### Domain 11: text, data formatting, conversion, i18n (3%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 53 | `pii_scanner_and_redactor` | high | none | **Missing** | Presidio plus Luhn, stable tokens, audit report. |
| 54 | `config_data_format_converter_validator` | high | `config-format-normalize` | **Dev-Ready** | Add TOML/XML/ENV and schema validation, then certify. |
| 55 | `text_unicode_cleaner_and_unit_normalizer` | medium_high | `unit-dim-convert`, `unit-currency-calc`, `text-field-extract` | **Dev-Ready** | Add mojibake and punctuation normalization. |
| 56 | `local_semantic_index_and_rerank_search` | very_high | P90 FTS internals, no skill | **Missing** | Ship SQLite FTS5 + sqlite-vec + RRF + reranker as a skill. |

### Domain 12: browser and portal automation (6%)

| # | v4 skill | Freq | Current P90 coverage | Status | Gap / next action |
| --- | --- | --- | --- | --- | --- |
| 57 | `a11y_tree_web_form_filler` | high | none | **Missing** | Playwright MCP snapshot refs, pre-submit snapshot, confirm gate. |
| 58 | `portal_statement_and_invoice_downloader` | high | none | **Missing** | User login handoff, download SHA manifest, no stored credentials. |
| 59 | `web_price_availability_and_status_checker` | high | none | **Missing** | Price/stock parse, history SQLite, robots and ToS check. |
| 60 | `automated_web_smoke_and_regression_runner` | medium_high | `web-api-qa-audit`, `html-head-audit` | **Dev-Ready** | HTTP-level only. Add Playwright traces and failure screenshots. |

## 4. Local inventory (67 skills)

**Certified (22):** `branch-name-gen`, `chart-builder`, `chmod-symbolic-calc`, `conventional-commit`, `crm-lead-qualify`, `invoice-extract`, `json-card-extract`, `json-repair-validate`, `shipping-tracking-extract`, `ssh-config-entry`, `tax-1099-extract`, plus O*NET shards `s0116`, `s0432`, `s0853`, `s0882`, `s0981`, `s1065`, `s1261`, `s1363`, `s1378`, `s1436`, `s1498`.

**Dev-Ready (44):** `accounting-journal-entry`, `business-formula-calc`, `clinical-lab-normalize`, `code-diff-review`, `config-format-normalize`, `config-policy-audit`, `contact-address-vcard`, `csv-table-normalize`, `d1-audio-image-router`, `d1-batch-search-filter`, `data-profile-plan`, `datetime-normalize`, `doc-find`, `doc-template-generate`, `editorial-chart-spec`, `email-inbox-organize`, `file-organize-plan`, `formula-advisor`, `formula-calc-engine`, `hr-resume-rubric-score`, `html-head-audit`, `intent-router`, `legal-clause-extract`, `log-incident-timeline`, `media-triage`, `mfg-qa-spec-check`, `multi-step-runner`, `omni-filter-triage`, `pipeline-plan-route`, `policy-checklist-verdict`, `policy-rule-audit`, `record-match-reconcile`, `record-reconcile-diff`, `schedule-sla-calc`, `schema-field-map`, `security-vuln-triage`, `spreadsheet-builder`, `spreadsheet-formula-build`, `sql-schema-transform`, `table-format-convert`, `text-field-extract`, `unit-currency-calc`, `unit-dim-convert`, `web-api-qa-audit`.

**Built-Needs-Tuning (1):** `dataset-query` (0 held-out cases).

**Note:** 41 of the 60 v4 rows have no local equivalent. The 44 Dev-Ready skills are components, not the v4 task packages; naming and scope differ. Do not market a component as a v4 row.

## 5. Specialist fleet integration

### 5.1 Lane table

Keep `LFM3-1.7B` as the only text router and extractor. Everything else is a lane behind a deterministic client. All models are at or below 3B, pinned by revision and SHA-256.

| Lane | Model | Params / license | Role | Est. resident |
| --- | --- | --- | --- | --- |
| L0 text | `LFM3-1.7B` Q4_K_M | 1.73B, Liquid license | Router, extractor, card writer, final narrator | 1.1 GB |
| L1 decision | `d1-2B` Q4_K_M plus `mmproj` Q8 | 1.92B, Liquid license | Enum/boolean answers and image route | 1.21 GB |
| L2 OCR | `PaddleOCR-VL-1.6` | 0.9B, Apache-2.0 | Default page parser, 96.34 OmniDocBench v1.6 | 1.8 GB |
| L2 OCR fast | `GLM-OCR` | 0.9B, open weights | 1.86 pages/s, HTML tables, KIE JSON | 1.8 GB |
| L3 vector | `baidu/Unlimited-SVG` | 3B total / 0.5B active, MIT | Image, floorplan, logo to editable SVG | 3.0 GB int8 |
| L3 fallback | `VTracer 1.0` | Rust, MIT | Exact-pixel color vector tracing | 0.1 GB |
| L4 audio | `LFM3-Omni-2B` | 2B | Audio understanding and short clips | 1.6 GB |
| L4 ASR | `Parakeet TDT` 0.6B | CC-BY-4.0 | Long batch transcription, no silence hallucination | 1.2 GB |
| L4 TTS | `Kokoro-82M` | 82M, Apache-2.0 | Commercial-safe narration | 0.3 GB |
| L5 browser | Playwright MCP | n/a | Accessibility tree and refs, no screenshots | 0.2 GB |

A 12 GB GPU cannot hold every lane. Load at most two specialist lanes at once, with a 120 s idle unload. L0 plus one L2 or L3 lane is the normal shape. On Apple Silicon use the same policy against unified memory.

`LFM3-Omni-2B` is not in the pack's fleet list (the pack lists Parakeet, Moonshine, Whisper, and Kokoro). Treat it as our addition, not pack content. Keep Parakeet as the long-form ASR path because Omni is a short-clip and understanding model.

### 5.2 Hard architecture constraint

`p90 scan --strict` bans `os`, `subprocess`, `socket`, `requests`, and `urllib` inside `skills/<id>/scripts/`. OCR, browser, ExifTool, ffmpeg, and model calls therefore cannot live in a skill script.

Put every side effect in one outer shell, matching the existing `multi-step-runner` split:

- `scripts/p90_specialist.py`: lane client, health probe, lazy load, TTL unload, JSON schema validation, escalation.
- `src/p90/lanes.py`: pinned lane registry, license allowlist, RAM budget, `specialist_model` resolution.
- `skills/<id>/scripts/check.py`: invariants only, no network and no subprocess.
- `skills/<id>/scripts/render.py`: deterministic card to artifact, no network.

Manifests may carry an unknown key without failing validation today. Add this optional block to any specialist skill:

```json
"specialist_model": {
  "lane": "ocr",
  "model": "PaddleOCR-VL-1.6",
  "revision": "<pinned commit>",
  "sha256": "<weights sha256>",
  "temperature": 0.0,
  "output_schema": "references/ocr.schema.json"
}
```

`src/p90/schema.py` only checks `decision_model` today. It will accept this key, but nothing consumes it. Wave 4 must add lane resolution to `src/p90/runner.py` or the client, or the key is inert.

### 5.3 Lane contracts

| Lane | Input | Output | Deterministic gate | Escalate if |
| --- | --- | --- | --- | --- |
| OCR | One page image or PDF page, max 2048 px long edge | Markdown plus block JSON with bbox and confidence | Text checksum on fixtures, table `subtotal + tax == total`, empty-page detection | Rotated >15 degrees, page >2x resolution cap, confidence below floor |
| SVG | PNG/JPG after alpha-on-white pad | SVG plus SSIM report | `resvg` rasterize, SSIM >= 0.97 for logos, path count sane | Photo input, text smaller than 6 px, SSIM below gate |
| Audio | 16 kHz mono WAV, VAD segments | Transcript plus segments plus SRT/VTT | WER on 3 pinned clips, no empty segment, duration match | Music-dominant, no speech, >30 min without chunking |
| Browser | URL plus typed form spec | Filled form state plus pre-submit snapshot | A11y snapshot refs all resolve, no submit without confirm | Login, captcha, payment, delete, anything irreversible |

### 5.4 Routing rules

1. Resolve lane from `specialist_model.lane`; never guess from file extension alone.
2. If the lane is down, return `{"action":"escalate","reason":"lane_unavailable"}`. Never silently substitute L0 for OCR, SVG, or browser work.
3. `requires_human_confirm` rows (20, 57, and any submit) stop before the action and hand back a snapshot.
4. All arithmetic, hashes, unit conversion, and date math stay in scripts. The model returns bounded JSON only.
5. Log lane, model revision, SHA-256, prompt hash, and output digest into the artifact manifest.
6. License allowlist blocks non-commercial TTS (Breeze TTS 2, Fish Audio S2 Pro, Voxtral TTS).

## 6. The 4 pipelines mapped to our runners

### 6.1 What exists

| Piece | State | Exact path / command |
| --- | --- | --- |
| Plan from a request plus catalog | Dev-Ready | `skills/pipeline-plan-route` emits `{steps:[{step_id,skill,input_from,output_key,params}],checkpoint_keys}` |
| Plan execution and resume | Dev-Ready | `scripts/p90_multi_step_runner.py --plan plan.json --case case.json --execute` |
| Plan schema and state validation | Dev-Ready | `skills/multi-step-runner/scripts/check.py` |
| Chain driver | **Absent** | `scripts/p90_chain.py` does not exist in the repo |
| Schema adapter | **Absent** | `pipeline-plan-route` output is not accepted by the runner |

The two plan shapes differ:

- `pipeline-plan-route`: `step_id`, `skill`, `input_from`, `output_key`, `params`, plus `checkpoint_keys`.
- `multi-step-runner` and the runner: `n`, `skill`, `input.source`, `produces`, plus `verify` and `resume`.

There is no converter. That is the single biggest integration gap in this section. Build `scripts/p90_chain.py` as the converter and driver, not a second executor:

```sh
python3 scripts/p90_chain.py \
  --pipeline-plan chain.json \
  --case case.json \
  --workdir /tmp/p90-run \
  --artifacts artifacts.json \
  --execute
```

It should map step k `input_from` to the case input or the previous `produces`, fill `produces` from a declared artifact map, call the existing runner, and write one `chain-state.json` that carries `checkpoint_keys` plus artifact digests. That keeps one executor and one state validator.

### 6.2 Pipeline status

| Pipeline | Steps | v4 skills needed | Runnable today | Blocking gap |
| --- | ---: | --- | --- | --- |
| `email_receipt_to_tax_ready_excel` | 5 | 18, 21, 14, 10, 7, 8, 9 | **No, 3 of 5 steps partial** | Sieve, attachment router, OCR table, categorizer; workbook is dev-ready only |
| `scanned_blueprint_or_diagram_to_editable_svg_dxf` | 3 | 44, 39 | **No, 0 of 3** | No image batch, no SVG model, no DXF export |
| `inbox_zero_daily_autopilot` | 4 | 18, 20, 19, 23 | **No, 1 of 4** | Sieve, RFC 8058, ICS writer; triager lacks auth gate |
| `recorded_lecture_or_meeting_to_tasks_and_anki` | 3 | 41, 22, 49 or 50 | **No, 0 of 3** | ASR lane, action items, Anki or vault |

### 6.3 Exact step wiring

**Pipeline 1: email receipt to tax-ready Excel**

1. `email-sieve-and-gmail-filter-compiler` → `email-attachment-to-ocr-ledger-router` (DMARC gate, extract PDF/image attachments).
2. `receipt-invoice-form-kie-extractor` (GLM-OCR to JSON KIE plus HTML table).
3. `html-ocr-table-to-verified-excel` (grid unroll, Decimal totals check).
4. `csv-bank-and-table-normalizer` + `txn-rule-and-enum-categorizer` (merge bank CSV, regex first, enum on leftovers).
5. `live-formula-excel-workbook-builder` (5 tabs plus `Audit_Provenance`).

**Pipeline 2: scan to SVG/DXF**

1. `batch-image-resize-convert-strip-exif` (alpha on white, pad 2048).
2. `image-to-editable-svg-and-dxf` (Unlimited-SVG temp 0.1 for CAD/text, VTracer for exact pixel logos).
3. `resvg` rasterize, SSIM gate, SVGO cleanup, optional `ezdxf` export.

**Pipeline 3: inbox zero**

1. Deterministic Sieve plus SPF/DKIM/DMARC plus List-Id filter.
2. `rfc8058-newsletter-audit-and-unsubscriber` (weekly, user-approved, one-click POST).
3. `email-header-auth-and-inbox-triager` (L0 enum triage on remaining human mail).
4. `ics-calendar-timezone-and-reply-drafter` (free/busy, Drafts-only).

**Pipeline 4: lecture to tasks and Anki**

1. `sota-local-asr-transcribe-and-subtitle` (Silero VAD, Parakeet or WhisperX).
2. `meeting-transcript-to-action-items` (quote-grounded owners, ISO dates).
3. `anki-apkg-flashcard-builder` or `markdown-vault-frontmatter-normalizer`.

### 6.4 Integration order

1. Build `scripts/p90_chain.py` converter plus driver. Add a round-trip test from a 5-step pipeline plan to a runner plan.
2. Add 4 pipeline-shaped dev cases to `skills/pipeline-plan-route/evals/dev.jsonl` and 4 held-out cases. Its current split is 11 dev, 17 held-out. Recertify.
3. Add missing skill ids to the runtime catalog line format. No retraining is needed; the catalog is passed at runtime.
4. Only then wire lanes. A planner that cannot name a skill cannot use a lane.

## 7. Wave 4: next 10 highest-ROI builds

Ranking rule: domain weight × frequency × unblocks a pipeline × deterministic verifier strength. Effort is S (one session), M (two or three), L (needs a lane plus fixtures).

| # | Build (kebab unit id) | Domain | Why now | Specialist | Effort | Gate before merge |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `email-sieve-and-gmail-filter-compiler` | D4, 12% | Unblocks pipelines 1 and 3; pure text; no lane | none | M | `sievec` when present, else a RFC 5228 subset parser; 20 golden filters; never apply |
| 2 | `sota-ocr-pdf-and-image-parser` | D3, 12% | Unblocks pipeline 1; the missing input to all document work | PaddleOCR-VL-1.6 | M | 30 page fixtures; layout JSON schema; empty-page and rotation detection |
| 3 | `receipt-invoice-form-kie-extractor` | D3, 12% | Upgrade the certified text extractor to scans | GLM-OCR | M | 20 scanned invoices; Decimal totals; KIE schema |
| 4 | `html-ocr-table-to-verified-excel` | D2, 14% | Pipeline 1 step 3; checksum is cheap and strong | none | S | Grid unroll; `subtotal + tax == total`; no merged-cell drift |
| 5 | `txn-rule-and-enum-categorizer` | D2, 14% | Pipeline 1 step 4; highest-volume spreadsheet task | none | S | Closed enum; regex-first; 100 rows; unknown category rejected |
| 6 | `duckdb-csv-sql-analyst` | D2, 14% | Finish `dataset-query`: 0 held-out cases today | none | S | SELECT-only parser; 30 blind cases; write and DDL refused |
| 7 | `typst-report-invoice-resume-builder` | D3, 12% | Deterministic PDF for invoices, reports, worksheets | none | S | PDF compiles; extracted text equals card; no overflow; `.typ` shipped |
| 8 | `photo-media-exif-sorter` | D5, 7% | High-frequency personal admin; ExifTool is deterministic | none | S | 200 files; capture-date fallback; collision policy; dry-run manifest |
| 9 | `a11y-tree-web-form-filler` | D12, 6% | Only browser capability that a 1.7B can run reliably | Playwright MCP | M | A11y refs resolve; pre-submit snapshot; confirm gate; 10 forms |
| 10 | `pii-scanner-and-redactor` | D11, 3% | Cross-cutting trust gate for email, OCR, and CRM | none | S | Luhn-valid detection; 30 docs; stable tokens; audit report |

Reserves if a slot frees up: `meeting-transcript-to-action-items` (unblocks pipeline 4 after ASR), `markdown-vault-frontmatter-normalizer`, `pdf-batch-ops-and-form-filler`.

### Expected lift, stated honestly

Coverage = `sum(domain_weight × covered_fraction) / 108`, partial rows at 0.5.

| Scenario | Built coverage | Certified coverage | Pipelines runnable |
| --- | ---: | ---: | ---: |
| Today | 27% | 4.6% | 0 of 4 |
| Wave 4 complete | about 43% | about 6% | 0 of 4 (2 need lanes) |
| Wave 4 plus a cert sweep of the 11 Dev-Ready skills | about 43% | about 22% | 0 of 4 |
| All 41 missing built, lanes live, chain driver done | about 100% | depends on certs | 4 of 4 |

The cert sweep is the cheaper lever. Certifying 11 Dev-Ready skills adds about 17 points of **certified** coverage without writing a new skill. Run it in parallel with Wave 4.

10 skills do not reach 90%. Reaching 90% honest coverage needs the remaining 31 missing skills, the L2/L3/L4/L5 lanes, and the chain driver. Say "about 43% of the v4 60" after Wave 4, never "90%".

## 8. Pack defects and risks

1. **Domain weights sum to 108%, not 100%.** Any coverage percentage must be normalized against 108 and labeled as such.
2. **The pack is entirely greenfield.** All 60 `legacy_script_ref` values point to files that do not exist, and all 60 `script_entrypoint` paths use `scripts/run.py`, which our skills do not use (we use `check.py` and `render.py`). Treat every row as a build, not a rename.
3. **`scripts/p90_chain.py` is referenced in the task brief but absent.** Either add it as the plan converter and driver, or remove the name from docs.
4. **The 600-task benchmark harness is a spec only.** `p90` has no benchmark command and no Recall@5/MRR/oracle grader implementation. The 90% claim cannot be tested until that harness exists.
5. **Blueprint ids use underscores, our directories use kebab-case.** Use `unit_id` for directories and `skill_id` only as a pack key.
6. **Specialist names are not in `DECISION_MODELS`.** `paddleocr-vl-1.6-0.9b`, `glm-ocr-0.9b`, `baidu-unlimited-svg`, `parakeet-tdt`, `kokoro-82m`, and `playwright-mcp` need a lane registry, not the decision registry.
7. **`LFM3-Omni-2B` is not in the pack.** It is a local addition; document it as such.
8. **The scoreboard is stale.** Cert files show 22; the scoreboard shows 18. Regenerate with `PYTHONPATH=src python3 -m p90 scoreboard --write`.
9. **A cert does not equal safety for third-party skills.** The 22 certified skills are our own. Keep that distinction in any public claim.

## 9. Verification commands

```sh
cd /Users/baney/Projects/project-90

# Inventory and certification evidence
python3 - <<'PY'
import json, glob
for p in sorted(glob.glob('results/*/p90-cert.json')):
    d = json.load(open(p))
    print(d['skill_id'], d['certified'], d['distilled_total'], d['distilled_failures'])
PY

# Structural checks
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# Regenerate the stale scoreboard after the next cert sweep
PYTHONPATH=src python3 -m p90 scoreboard --write

# Plan round trip once scripts/p90_chain.py exists
python3 scripts/p90_multi_step_runner.py --plan /tmp/plan.json --case /tmp/case.json --dry-run
```

## 10. Recommended next action

Build the chain converter first (`scripts/p90_chain.py`), then Wave 4 items 1 to 5. Those five unblock pipeline 1 and produce the largest single jump in share-weighted coverage. Run the 11-skill cert sweep in parallel. Do not start new domain builds until the converter and pipeline 1 are green, or Wave 4 will add skills that still cannot compose.
