# Company suffixes, person names, Markdown graph, Terraform state and fuzzy taxonomy

Return one compact single-line JSON object with exact keys `task_id` and `input`.
Choose `task_id` from the table using the original top-level key, even for empty, null, or scalar values.
Copy the complete original JSON object into `input` verbatim without editing, filtering, omitting, or substituting any nested key, string, number, or array element.
Keep the outer top-level key inside `input` even when its value is empty (for example, `{"key":{}}` becomes `"input":{"key":{}}`, never `"input":{}`).
Keep nested empty-string objects intact (for example, `{"key":{"field":""}}` becomes `"input":{"key":{"field":""}}`, never `"input":{"key":""}`). Never put `task_id` inside `input`.

| Top-level JSON key | task_id |
| --- | --- |
| `"company_name"` | `std-company-legal-suffix-strip` |
| `"person_name"` | `std-person-name-parse-split` |
| `"md_graph"` | `std-obsidian-backlink-orphan-map` |
| `"tf_orphan"` | `std-terraform-state-orphan-audit` |
| `"fuzzy_canon"` | `std-lookup-fuzzy-canon-map` |

## Example

Input
{"company_name":{"name":"Acme Tools & Supply, Inc."}}

Output
{"task_id":"std-company-legal-suffix-strip","input":{"company_name":{"name":"Acme Tools & Supply, Inc."}}}
