---
name: mfg-wire-harness-cut-crimp-bom
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Harness From-To wire table + crimp specs to cut-length & pull-force audit | `mfg-wire-harness-cut-crimp-bom` |
| Production schedule + routing op times to workcenter capacity overload JSON | `mfg-workcenter-routing-cap-sum` |
| Sequential lot inspection pass/fail stream to ANSI/ASQ Z1.4 switching state | `mfg-z14-switching-rule-fsm` |
| Record production data, such as weight and amount of product processed, type of product | `onet-10063-record-production-data-weight-amount` |
| Read work orders to determine quantities and types of products to be baked, dried, or roasted | `onet-10065-read-orders-quantities-types-products` |
| Measure and inspect machined parts to ensure conformance to product specifications | `onet-10078-measure-inspect-machined-parts-conformance` |
| Read work orders or blueprints to determine specified tolerances and sequences of operations for machine setup | `onet-10079-read-orders-blueprints-specified-tolerances` |
| Examine prescriptions, work orders, or broken or used eyeglasses to determine specifications for lenses | `onet-10535-examine-prescriptions-orders-broken-used` |
| Analyze job orders, drawings, blueprints, specifications, printed circuit board pattern films | `onet-11961-analyze-job-orders-drawings-blueprints` |
| Compare encoded tapes or computer printouts with original part specifications and blueprints | `onet-11964-compare-encoded-tapes-computer-printouts` |
| Enter coordinates of hole locations into program memories by depressing pedals or buttons of programmers | `onet-11965-enter-coordinates-hole-locations-program` |
| Write programs in the language of a machine's controller and store programs on media | `onet-11966-write-programs-language-machine-controller` |
| Enter computer commands to store or retrieve parts patterns, graphic displays | `onet-11968-enter-computer-commands-store-retrieve` |
| Prepare geometric layouts from graphic displays | `onet-11969-prepare-geometric-layouts-graphic-displays` |
| Write instruction sheets and cutter lists for a machine's controller | `onet-11970-write-instruction-sheets-cutter-lists` |
| Sort shop orders into groups to maximize materials utilization and minimize machine setup time | `onet-11971-sort-shop-orders-groups-maximize` |
| Record specifications, production operations | `onet-12029-record-specifications-production-operations-final` |
| Create a master pattern for each size within a range of garment sizes | `onet-12200-create-master-pattern-each-size` |
| Examine sketches, sample articles, and design specifications to determine quantities, shapes | `onet-12207-examine-sketches-sample-articles-design` |
| Prepare switching orders that will isolate work areas without causing power outages | `onet-12300-prepare-switching-orders-isolate-areas` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Enter coordinates of hole locations into program memories by depressing pedals or buttons of programmers
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-11965-enter-coordinates-hole-locations-program","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare switching orders that will isolate work areas without causing power outages
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-12300-prepare-switching-orders-isolate-areas","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Harness From-To wire table + crimp specs to cut-length & pull-force audit
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"mfg-wire-harness-cut-crimp-bom","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
