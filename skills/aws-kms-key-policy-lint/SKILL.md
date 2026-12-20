---
name: aws-kms-key-policy-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| AWS KMS key policy JSON to lockout-prevention & least-privilege audit | `aws-kms-key-policy-lint` |
| Trivy container scan JSON + waiver policy to expired-waiver & fixable table | `container-trivy-cve-waiver` |
| API gateway CORS config JSON/YAML to credentials+wildcard vulnerability audit | `cors-config-wildcard-audit` |
| AI system spec JSON to EU AI Act Annex III risk-tier & doc checklist | `leg-ai-act-risk-tier-audit` |
| ML training dataset manifest JSON to commercial-use & opt-out compliance | `leg-ai-dataset-license-audit` |
| LLM/AI vendor enterprise agreement to zero-retention & isolation JSON | `leg-ai-vendor-zdr-risk-audit` |
| Immutable backup restore-drill log JSON to RPO/RTO & checksum pass audit | `leg-airgap-restore-test-verify` |
| Public API/CDN access logs + robots.txt/ToS rules to scraper takedown | `leg-api-copyright-rate-scrape` |
| B2B API integration agreement to mTLS, OAuth2 & webhook HMAC rules JSON | `leg-api-gateway-mtls-sla` |
| Vendor business-continuity contract clause + test table to cadence audit | `leg-bcdr-annual-test-audit` |
| Compiled container/binary ELF/PE string & symbol dump to embedded OSS | `leg-binary-license-embed-audit` |
| BIPA/privacy class-action hold notice vs auto-deletion cron to override | `leg-biometric-bipa-lit-hold` |
| Board-meeting PDF distribution log to watermark, offline-expiry & wipe | `leg-board-packet-drm-expiry-qa` |
| Diligent/BoardEffect portal user & committee ACL JSON to privilege audit | `leg-board-portal-acl-segregate` |
| Homoglyph/typosquat domain scan JSON + MX/TLS data to phishing risk tier | `leg-brand-typosquat-dns-triage` |
| Data-breach affected logs + SIEM retention rules to preservation scope | `leg-breach-litigation-hold-map` |
| MSA, DPA & SLA incident clauses to shortest binding notification hours | `leg-breach-notice-clock-harmonize` |
| Playwright localStorage/IndexedDB dump to undeclared tracking keys JSON | `leg-browser-storage-tracker` |
| VDP / Bug Bounty program terms to safe-harbor, in-scope & SLA JSON | `leg-bug-bounty-policy-terms` |
| Cloud encryption schedule text to BYOK/HYOK, rotation & revocation JSON | `leg-byok-cmk-kms-sla-extract` |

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
