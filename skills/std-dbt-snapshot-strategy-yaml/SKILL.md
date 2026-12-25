---
name: std-dbt-snapshot-strategy-yaml
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming memo and reply with ONE compact JSON object: `{"workflow":"<slug>","fields":{...}}`

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Entity table spec to dbt Snapshot SCD2 timestamp/check YAML config | `std-dbt-snapshot-strategy-yaml` |
| IPv4 /24 & IPv6 /48 subnet truncation preserving group join keys | `std-pii-ip-subnet-anonymize` |
| Quasi-identifier groups audited for distinct & entropy l-diversity | `std-pii-l-diversity-audit` |
| Imperative Pandas transform steps to declarative Polars LazyFrame code | `std-polars-lazy-expr-plan` |
| Daily return series to CAGR, vol, Sharpe, Sortino & max drawdown | `std-portfolio-sharpe-sortino-mdd` |
| .proto message & enum specs compiled to normalized SQL CREATE TABLE | `std-protobuf-to-sql-ddl` |
| M/M/k & Erlang-C arrival/service rates to wait prob, Wq & staffing | `std-queuing-erlang-c-mmk-calc` |
| Binary scores (y_true, y_score) to exact tie-aware ROC-AUC & PR-AUC | `std-roc-auc-pr-auc-trapz` |
| Index-hostile OR predicate rewritten to disjoint UNION / UNION ALL | `std-sql-or-to-union-all-rewrite` |
| Tall event rows to fixed-column pivoted crosstab via FILTER/CASE SQL | `std-sql-pivot-conditional-agg` |
| PostgreSQL queries (DATE_TRUNC/ILIKE/::cast) ported to SQLite 3.45+ | `std-sql-postgres-to-sqlite-port` |
| Multi-level BOM table to recursive net-qty SQL with cycle guard | `std-sql-recursive-bom-explode` |
| Adjacency-list hierarchy to WITH RECURSIVE depth & subtree-sum SQL | `std-sql-recursive-tree-rollup` |
| Survey respondent table calibrated via iterative raking to marginals | `std-survey-weight-rim-rake` |
| Apache Thrift .thrift IDL diffs audited for field-ID & union breaks | `std-thrift-idl-compat-audit` |
| Local timestamp series across DST gaps/folds disambiguated to UTC | `std-time-series-dst-fold-resolve` |
| Trino/Presto SQL audited for cross-join blowups, TRY_CAST & partitions | `std-trino-presto-sql-lint` |
| Weighted sample (value, weight) table to exact weighted median & p95 | `std-weighted-percentile-rank` |
| Success/trial counts to Wilson score & Clopper-Pearson binomial CIs | `std-wilson-binomial-ci-calc` |
| Irregular dated cashflows (date, cents) to exact NPV & solved XIRR | `std-xirr-npv-cashflow-solve` |

## Extraction Rules

1. Match the ENTIRE title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to column 1 above and copy the exact `workflow` slug from column 2. Never guess from one word and never kebab-case the title.
2. Ignore lead-in lines (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`). Extract ONLY explicit `- key: value` bullets into `"fields"`:
   - Copy every bullet key verbatim. Never rename, abbreviate, drop, or invent keys; never turn title words or symbols into keys; never split prose inside one bullet.
   - Unquoted integers become JSON numbers (`8` -> `8`); unquoted `true`/`false`/`null` become JSON booleans/null.
   - A bullet written `- key: "..."` is a JSON string literal: the outer quotes are memo syntax, not part of the value. Copy ONLY the inner text as one JSON string: `- edges: "A>B=2|C=3"` -> `"edges":"A>B=2|C=3"`; `- code: "24"` -> `"code":"24"`; `- rows_csv: "k,v\n1,a"` -> `"rows_csv":"k,v\n1,a"`. Never put outer quote characters inside the JSON string, never write `\"` inside it, never double-escape `\n`, and never unquote `"24"` to `24`.
   - Values containing `;`, `|`, `>`, `=`, `,`, `:`, spaces, or punctuation stay ONE single JSON string; never split them into arrays or objects.
   - `[...]` arrays and `{...}` objects are valid JSON: copy every key and value verbatim; never unwrap `[1250]` or drop object fields.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output minified single-line JSON only: no prose, no thinking, no markdown fences.

## Examples (synthetic format only; never copy these keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- expr: "A>B=2|C=3; y?="
- items: [{"a":1,"b":"x"}]
- fields: 3
Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","expr":"A>B=2|C=3; y?=","items":[{"a":1,"b":"x"}],"fields":3}}

Input:
Ticket: Sample Freeform Intake
Incoming operational details below:
- note_text: Caller ref AB12. code X9. status ok.
- code: "24"
Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok.","code":"24"}}

Input:
Memo - Sample Empty Intake
Recorded parameters from intake:
(empty submission)
Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
