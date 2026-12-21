---
name: sec-tokenizer-json-special-tok
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Parish hall / wedding rental calendar + fee schedule to custodial & COI check | `gov-np-church-facility-rental-tie` |
| Community ensemble rehearsal attendance & instrument roster to seating/part audit | `gov-np-civic-orchestra-rehearsal` |
| Client emergency rent/utility aid request + landlord W-9/ledger to payout gate | `gov-np-rent-utility-assist-gate` |
| Civic board agenda items & committee time-allotments to Robert's Rules run-sheet | `gov-np-roberts-rules-agenda-plan` |
| Free VITA tax / legal-aid client bookings + certified volunteer slots to grid | `gov-np-vita-legal-clinic-matcher` |
| Volunteer fire/EMS call-response, drill & duty logs to annual LOSAP points | `gov-np-vol-fire-ems-losap-points` |
| Grant line-item budget to direct/indirect cap & match-ratio tie-out | `grant-budget-indirect-tie` |
| Grant award deliverable dates to compliance & narrative-report .ics pack | `grant-reporting-milestone` |
| tokenizer.json & tokenizer_config.json to special-token audit | `sec-tokenizer-json-special-tok` |
| Multi-turn tool-calling SFT JSONL to tool_call_id & JSON lint | `sec-tool-trace-sft-validate` |
| NVIDIA Triton config.pbtxt to batch, tensor & dynamic batcher | `sec-triton-model-config-pbtxt` |
| Local TTS benchmark logs (Kokoro/Piper/Qwen3) to RTF & clip QA | `sec-tts-kokoro-piper-bench` |
| Vector DB collection spec (Qdrant/pgvector) to dim & HNSW lint | `sec-vector-db-qdrant-schema` |
| vLLM GPU specs + model config to KV block & max-seqs budget | `sec-vllm-kv-block-budget` |
| vLLM /metrics Prometheus dump to TTFT, TPOT & KV sat card | `sec-vllm-prometheus-slo` |
| Multi-GPU VRAM array + GGUF layer sizes to --tensor-split | `sec-vram-multi-gpu-split` |
| YOLO TXT / COCO JSON labels to bbox bounds & category audit | `sec-yolo-coco-bbox-validate` |
| Agent SKILL.md directory to line-cap, frontmatter & trigger-budget audit | `skill-frontmatter-lint` |
| Generated eval cases JSONL to near-duplicate & template-collapse audit | `synthetic-seed-dedupe` |
| MCP/OpenAI function-calling JSON tool defs to strict schema lint | `tool-call-schema-validate` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
