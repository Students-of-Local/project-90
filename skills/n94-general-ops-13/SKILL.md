---
name: n94-general-ops-13
description: Route LLM eval diff, GPU telemetry, image resolution, llama-bench, Whisper queue/VRAM/SRT, quant RAM gate, prompt A/B, TTS lexicon, Silero VAD, W&B run, Android manifest, icon asset, deep link, iOS entitlements/Info.plist/privacy, crash triage, and strings parity memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 13

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| heldout_bare.json vs heldout_distilled.json to case flip table | `sec-eval-bare-vs-distill-diff` |
| nvidia-smi CSV telemetry logs to thermal & ECC health report | `sec-gpu-nvidia-smi-telemetry` |
| Vision dataset image stats CSV to corrupt/outlier filter plan | `sec-image-dataset-res-audit` |
| llama-bench JSON/CSV sweep to pp512/tg128 speedup table | `sec-llamacpp-bench-csv-rollup` |
| Audio upload arrival rate + Whisper RTF to worker queue sizing | `sec-local-whisper-queue-size` |
| Candidate local models + quants CSV to <=3B & <=2.5GB gate | `sec-model-quant-ram-matrix` |
| Prompt v1 vs v2 eval CSVs to pass, token & cost delta table | `sec-prompt-diff-ab-metrics` |
| TTS custom pronunciation CSV/PLS to IPA & word-collision lint | `sec-tts-pronounce-lexicon` |
| Silero VAD speech timestamp JSON to overlap & bounds audit | `sec-vad-silero-chunk-audit` |
| Training run metrics CSV to best-step & NaN-divergence card | `sec-wandb-mlflow-run-compare` |
| Whisper.cpp model quant + audio batch specs to RTF & RAM plan | `sec-whisper-ggml-vram-bench` |
| Whisper SRT/VTT transcript + audio duration to pacing QA | `sec-whisper-srt-align-check` |
| AndroidManifest.xml to exported-component & dangerous-permission audit | `android-manifest-perm-audit` |
| AppIcon.appiconset / mipmap file list to missing-size & alpha-channel QA | `app-icon-asset-audit` |
| App bundle/package IDs + paths to valid AASA & assetlinks.json | `deeplink-aasa-assetlinks` |
| Debug vs Release .entitlements plists to aps-environment & capability audit | `ios-entitlements-diff` |
| iOS Info.plist + used APIs to missing NS*UsageDescription & ATS audit | `ios-info-plist-privacy-lint` |
| SDK API & data-collection inventory to valid PrivacyInfo.xcprivacy | `ios-privacy-manifest-xml` |
| Symbolicated crash JSON batch to top-frame signature & version rollup | `mobile-crash-group-triage` |
| iOS Localizable.strings / Android strings.xml to %@/%d placeholder audit | `mobile-strings-parity` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
