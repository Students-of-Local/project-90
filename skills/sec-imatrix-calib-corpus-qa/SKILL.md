---
name: sec-imatrix-calib-corpus-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| GGUF imatrix calibration text corpus to diversity & UTF-8 QA | `sec-imatrix-calib-corpus-qa` |
| Truncated/malformed LLM JSON output to strict repair triage | `sec-json-repair-diff-audit` |
| Raw dataset JSONL file to malformed-line & control-char audit | `sec-jsonl-utf8-control-clean` |
| KServe InferenceService YAML to GPU limits & storageUri lint | `sec-kserve-inferencesvc-lint` |
| Local LanceDB/DuckDB table stats JSON to compaction trigger | `sec-lance-duckdb-index-audit` |
| LLM observability trace span JSONL to latency & token tie-out | `sec-langfuse-otel-trace-eval` |
| LiteLLM proxy config.yaml to fallback cycle & rate-limit lint | `sec-litellm-router-yaml-lint` |
| llama.cpp GBNF grammar file to undefined rule & cycle lint | `sec-llamacpp-grammar-gbnf-lint` |
| LAN RPC worker RAM/VRAM/NIC table + large GGUF to node split | `sec-llamacpp-rpc-cluster-plan` |
| llama-server VRAM budget + slot count to -c & -ctk/-ctv plan | `sec-llamacpp-slot-concurrency` |
| GPU Watts, tok/s & utility $/kWh to cost per 1M local tokens | `sec-local-ai-electricity-roi` |
| LoRA adapter_config.json + base config.json to compat audit | `sec-lora-adapter-compat-audit` |
| MCP client config (.mcp.json/claude_desktop) to key & path audit | `sec-mcp-server-config-audit` |
| MCP tool schemas JSON to prompt token overhead & bloat audit | `sec-mcp-tool-token-overhead` |
| Apple Silicon Unified Memory + MLX quant model to max-ctx plan | `sec-mlx-lm-unified-mem-calc` |
| Base model, LoRA & dataset SPDX/terms table to compat check | `sec-model-license-compat` |
| NER CoNLL / JSONL dataset to BIO transition & length audit | `sec-ner-bio-tag-sequence-chk` |
| Ollama manifests vs blobs directory tree to orphan blob report | `sec-ollama-blob-orphan-audit` |
| Ollama Modelfile to FROM, PARAMETER & TEMPLATE directive lint | `sec-ollama-modelfile-lint` |
| Ollama ps & show JSON output to VRAM split & digest audit | `sec-ollama-show-manifest-audit` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
