---
name: api-token-cost-estimator
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Workload token logs + provider price table to exact cloud-vs-local ROI | `api-token-cost-estimator` |
| Fine-tuning chat JSONL to role-alternation & empty-turn validator | `chat-jsonl-role-lint` |
| Markdown/code docs to overlap-verified, heading-preserving chunk JSONL | `embedding-chunk-boundary` |
| Model arch JSON (layers/KV heads/quant) to exact RAM/VRAM budget table | `gguf-vram-kv-calculator` |
| Model eval JSONs + license to HuggingFace README YAML frontmatter | `model-card-metadata-yaml` |
| Prompt template files + caller payloads to missing/unused var diff | `prompt-template-var-audit` |
| RAG answer + retrieved chunks to exact citation & claim-support audit | `rag-citation-grounding-check` |
| Agent2Agent /.well-known/agent.json card to spec lint | `sec-a2a-agent-card-lint` |
| Agent harness run config JSON to finite step/cost/time guard | `sec-agent-loop-budget-guard` |
| Agent skill folder to SKILL.md line-cap & ref-link audit | `sec-agent-skill-md-budget` |
| Autonomous agent tool policy JSON to approval-gate audit | `sec-agent-tool-allowlist-lint` |
| ROCm rocm-smi JSON / macmon stats to GFX arch & VRAM card | `sec-amd-rocm-smi-health` |
| Speaker diarization RTTM file to overlap & duration bounds | `sec-asr-diarization-rttm-chk` |
| Axolotl / LLaMA-Factory training YAML to seq_len & LoRA lint | `sec-axolotl-trl-yaml-lint` |
| BentoML bentofile.yaml to pinned deps & include/exclude lint | `sec-bentoml-bentofile-lint` |
| Hybrid search index/query config JSON to analyzer parity check | `sec-bm25-stopwords-stem-audit` |
| Deterministic checker + unit tests to negative-case audit | `sec-checker-selftest-coverage` |
| ComfyUI workflow_api.json to broken link & resolution lint | `sec-comfyui-workflow-node-lint` |
| Ranked doc chunks + max_ctx to deterministic greedy pack plan | `sec-context-window-pack-plan` |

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
