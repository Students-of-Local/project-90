---
name: med-fhir-r4-to-r5-resource-diff
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router and Field Extractor

Read the incoming memo and return ONLY one compact JSON object with keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. A deterministic script validates the extracted fields first.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| FHIR R4 vs R5 resource JSON structural field rename & CodeableReference map | `med-fhir-r4-to-r5-resource-diff` |
| FHIR R4 Schedule + Slot + Appointment status-free/busy overlap verifier | `med-fhir-schedule-slot-appointment` |
| FHIR REST search query string (_include, date prefixes, token) parser | `med-fhir-search-query-string-parse` |
| FHIR StructureDefinition differential vs snapshot cardinality validator | `med-fhir-structuredefinition-lint` |
| FHIR R4/R5 SubscriptionStatus notification bundle sequence & gap detector | `med-fhir-subscription-topic-event` |
| FHIR R4 Task + ServiceRequest closed-loop referral state-machine audit | `med-fhir-task-servicerequest-loop` |
| FHIR batch $validate-code / $lookup request-response JSON parity audit | `med-fhir-terminology-tx-batch-check` |
| FHIR R4 Patient & RelatedPerson JSON vs US Core v6.1 profile audit | `med-fhir-uscore-patient-profile` |
| FHIR R4 ValueSet compose rules + CodeSystem JSON to deterministic $expand | `med-fhir-valueset-expand-membership` |
| FHIRPath invariant expressions vs sample FHIR R4 resource evaluator | `med-fhirpath-deterministic-eval` |
| EHR Break-the-Glass (BTG) emergency access log vs supervisor review SLA | `med-hipaa-atna-btg-review-sla` |
| EHR user access log + HR roster to self/family/VIP access anomaly flags | `med-hipaa-audit-log-snoop-anomaly` |
| De-identified cohort consistent per-patient date-shift delta verification | `med-hipaa-date-shift-delta-proof` |
| Tabular de-identified dataset quasi-identifiers to k-anonymity & l-diversity | `med-hipaa-k-anonymity-l-diversity` |
| HIPAA Limited Data Set (LDS) CSV vs 16 direct-identifier removal rules | `med-hipaa-limited-dataset-lds-audit` |
| Interface engine error-log HL7/X12 payload snippets to PHI-masked archive | `med-hl7-phi-mask-log-sanitizer` |
| HL7 v2 interface table mappings (0001/0002/0003/0078/0396) compliance check | `med-hl7-table-0396-0078-dict-lint` |
| HL7 v2 ACK/NAK (MSA/ERR) batch log to outbound MSH-10 error join table | `med-hl7v2-ack-msa-err-correlator` |
| HL7 v2 ADT^A40/A34/A47 patient merge MRG segment lineage resolver | `med-hl7v2-adt-mrg-patient-merge` |
| HL7 v2 ADT^A01/A02/A03/A04/A08/A11/A13 sequence to encounter timeline | `med-hl7v2-adt-state-timeline-check` |

## Extraction Rules

1. Match the ENTIRE first-line title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact table row and copy its exact `workflow` slug. Never guess from a word and never kebab-case the title.
2. Extract ONLY explicit `- key: value` bullets into `"fields"`. Ignore lead-in prose and never invent, rename, split, or drop keys (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`). Keep abbreviations like `btch_sz` exact.
3. A quoted bullet value like `- k: "a=b; c"` is a JSON string: emit `"a=b; c"`. The outer quote marks are syntax, NOT part of the value. Never put `\"` at the start or end of a field value, never add a second pair of quotes, and never unquote a quoted number like `"24"`.
4. Keep escapes and inner characters (`\n`, `\t`, `\r`, `\\`, `'`, `^`, `~`, `=`, `&`, `?`, `,`, `;`, `|`) exactly as written. Never double-escape `\n`, `\t`, or `\r`.
5. A bullet value that is a `{...}` object or `[...]` array is full JSON: copy every key and element verbatim. Never drop a nested key, never split an object, and never turn an object into a flat array.
6. Unquoted integers become JSON numbers (`8`, `-5`); unquoted `true` / `false` / `null` become JSON literals. Quoted values stay strings.
7. `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
8. Return compact one-line JSON only, with `"workflow"` first and `"fields"` second; no prose, thinking, or fences.

## Examples (synthetic format only; never copy these keys into real replies)

Input:
Subject: Sample Intake
Please review:
- batch: 8
- tags: "alpha,beta"
- meta: {"k":["x","y"]}
- rows: [{"a":1,"ok":true}]
- note: "a=b&c; d=e"

Output:
{"workflow":"<exact-slug-from-table>","fields":{"batch":8,"tags":"alpha,beta","meta":{"k":["x","y"]},"rows":[{"a":1,"ok":true}],"note":"a=b&c; d=e"}}

Input:
Work Request: Sample Empty
Submitted values for verification:
(empty submission)

Output:
{"workflow":"<exact-slug-from-table>","fields":{}}
