---
name: onet-7388-design-conduct-evaluate-experimental-operational
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design, conduct, and evaluate experimental operational models in cases where models cannot be developed | `onet-7388-design-conduct-evaluate-experimental-operational` |
| Report results of statistical analyses, including information in the form of graphs, charts, and tables | `onet-8953-report-results-statistical-analyses-form` |
| Process large amounts of data for statistical modeling and graphic analysis, using computers | `onet-8954-process-large-amounts-data-statistical` |
| Identify relationships and trends in data, as well as any factors that could affect the results of research | `onet-8955-identify-relationships-trends-data-well` |
| Analyze and interpret statistical data to identify significant differences | `onet-8956-analyze-interpret-statistical-data-identify` |
| Prepare data for processing by organizing information, checking for inaccuracies | `onet-8957-prepare-data-processing-organizing-checking` |
| Evaluate the statistical methods and procedures used to obtain data to ensure validity, applicability, efficiency | `onet-8958-evaluate-statistical-methods-used-obtain` |
| Design research projects that apply valid scientific techniques | `onet-8961-design-research-projects-apply-valid` |
| Examine theories, such as those of probability and inference | `onet-8967-examine-theories-probability-inference-discover` |
| A/B counts + Beta prior to exact analytical Beta posterior & P(B>A) | `std-bayes-ab-beta-posterior` |
| Fixed-coupon bond specs to ACT/ACT accrued interest, dirty price & YTM | `std-bond-yield-accrued-act-act` |
| Predicted probabilities (p_hat, y) to Brier score, log-loss & 10-bin ECE | `std-calibration-ece-brier-score` |
| R x C contingency table to expected counts, chi-square & Cramér's V | `std-chi-square-contingency-test` |
| Company names stripped of legal entity suffixes (Inc/LLC/GmbH/SA) | `std-company-legal-suffix-strip` |
| Predicted vs actual labels to precision, recall, F1, MCC & macro-avg | `std-confusion-matrix-metrics` |
| Legacy-to-new code crosswalk (1:1 / 1:N / N:1) preserving metric sums | `std-crosswalk-code-remapping` |
| Dashboards & ML consumers + dbt models to valid dbt exposures.yml | `std-dbt-exposures-lineage-yaml` |
| Full-refresh dbt SQL model converted to incremental merge with lookback | `std-dbt-incremental-merge-sql` |
| dbt manifest.json graph audited for untested PKs & orphan models | `std-dbt-manifest-orphan-audit` |
| Fact/dim schemas + KPI definitions to MetricFlow semantic_models YAML | `std-dbt-metricflow-semantic-yaml` |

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
