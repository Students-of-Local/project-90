---
name: n94-general-ops-12
description: N94 General Ops 12
---

# N94 General Ops 12

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Read scripts to determine location, set, and design requirements | `onet-9305-read-scripts-location-set-design` | `scenes, ext_n` |
| Video duration + sprite grid dims + interval to WebVTT seek-thumb file | `ops-media-image-sprite-sheet-map` | `dur_s, interval_s` |
| Photo catalog IPTC keywords CSV + thesaurus to canonical tag manifest | `ops-media-iptc-keyword-taxonomy` | `tags, canon` |
| Portfolio photos WxH + focal-point JSON to multi-aspect crop rects | `ops-media-photo-aspect-crop-manifest` | `w, h` |
| Photo EXIF subsec timestamp + pHash CSV to burst-cluster keeper plan | `ops-media-photo-burst-dedupe` | `shots` |
| Multi-camera shoot EXIF DateTimeOriginal CSV to merged rename plan | `ops-media-photo-filename-seq-fix` | `cams, seq_start` |
| Published web photo EXIF JSON audit to GPS, serial & PII scrub verify | `ops-media-photo-gps-privacy-strip` | `exif_keys` |
| Event image person-tags CSV vs signed release CSV to cleared manifest | `ops-media-press-photo-release-map` | `persons, released` |
| RAW camera file list + .xmp sidecar tree to orphan & unrated QA plan | `ops-media-raw-photo-sidecar-sync` | `raws, xmps` |
| Podcast RSS XML to Apple/Spotify required-tag & enclosure audit | `podcast-rss-itunes-audit` | `tags, has_enc` |
| PDF/book metadata dump to bleed, 300-DPI, CMYK & spine-width audit | `print-preflight-spec-audit` | `dpi, bleed_mm, cmyk` |
| Predicted vs gold label CSV to exact P/R/F1/MCC/confusion JSON | `confusion-matrix-metrics` | `tp, fp, fn` |
| Labeled classification JSONL/CSV to stratified split & imbalance report | `dataset-class-balance-report` | `counts` |
| Train/dev/heldout JSONL splits to exact & n-gram contamination audit | `eval-jsonl-leakage-audit` | `train_ids, eval_ids` |
| OCR/ASR hypothesis vs reference pairs to exact CER & WER JSON | `ocr-wer-cer-eval` | `ref, hyp` |
| Quantization sweep CSV (Q2..Q8) to Pareto-optimal accuracy-vs-GB frontier | `quant-benchmark-pareto` | `gb_a, acc_a, gb_b, acc_b` |
| ASR training JSONL manifest to duration bounds & hour rollup | `sec-audio-manifest-dur-sum` | `durs_s` |
| Model probability + gold label CSV to Brier score & 10-bin ECE | `sec-calibration-ece-brier` | `p_pct, label` |
| Vision-language caption JSONL to token cap & path existence | `sec-clip-caption-length-lint` | `words, cap` |
| Embedding vector stats CSV to unit-norm & NaN/dim audit | `sec-embedding-cosine-drift` | `dim, has_nan, norm_pct` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Match input quoting 1-for-1: unquoted numbers stay bare JSON integers; `true`/`false` stay booleans; quoted strings (`"a|b"`) stay plain JSON strings with single outer quotes only (no backslashes, no brackets).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Formatting Note

- Keep pipe-delimited string fields (`a|b|c`) as plain JSON strings with no inner quotes or backslashes.
