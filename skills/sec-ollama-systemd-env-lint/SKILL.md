---
name: sec-ollama-systemd-env-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Ollama systemd override.conf to bind safety & env bounds | `sec-ollama-systemd-env-lint` |
| ONNX model metadata JSON + host target to EP & shape check | `sec-onnx-runtime-ep-audit` |
| OpenWebUI / LocalAI compose YAML to auth & GPU mount lint | `sec-openwebui-docker-env-lint` |
| Project 90 domain shard JSON to schema, regex & dedupe audit | `sec-p90-registry-shard-lint` |
| Parquet footer metadata JSON to row-group size & null audit | `sec-parquet-rowgroup-audit` |
| Training/eval JSONL corpus to zero-residual PII audit | `sec-pii-scrub-dataset-audit` |
| Prompt-injection probe log JSONL to canary-leak detection | `sec-prompt-injection-canary` |
| Model checkpoint directory listing to .tmp & SHA-256 audit | `sec-pytorch-ckpt-shasum` |
| Retrieval qrels & ranked results JSONL to Recall@k, MRR & NDCG | `sec-rag-bm25-vector-mrr-eval` |
| RAG chunked corpus JSONL to token-length quantile & cap audit | `sec-rag-chunk-token-hist` |
| Ray Serve config.yaml to replica GPU sum <= cluster limit | `sec-ray-serve-deploy-yaml` |
| Cross-encoder reranker top-K & batch latency to SLA budget | `sec-reranker-latency-budget` |
| Red-team probe results JSONL to ASR % & false-refusal table | `sec-safety-redteam-asr-calc` |
| Model task profiles + sampling JSON to determinism & bounds QA | `sec-sampling-params-sanity` |
| Structured-output JSON Schema to strict-mode compatibility | `sec-schema-strict-mode-lint` |
| Target + draft model configs to speculative-decoding match | `sec-speculative-draft-pair-chk` |
| Local RAG SQLite DDL (FTS5 + vec0) to sync-trigger & dim lint | `sec-sqlite-vec-fts5-schema` |
| Teacher candidate outputs + verifier logs to passing corpus | `sec-synth-data-reject-sample` |
| Eval case metadata JSONL to slice-coverage gap matrix | `sec-synthetic-persona-cov` |
| TensorRT-LLM engine spec to batch, seq-len & plugin flag lint | `sec-tensorrt-llm-build-plan` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
