---
name: ops-xlsx-circular-ref-dag
description: Route one office, publishing, spreadsheet, document QA, or allocation JSON specification (15 standards) into a two-key JSON envelope with handler first and input second.
---

# Office Publishing, Spreadsheet & Document QA Suite (15 Standards)

Return one JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY the JSON object. No markdown fences, no commentary.
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"xlsx_cycle_dag"` | `ops-xlsx-circular-ref-dag` |
| `"docx_headings"` | `ops-docx-heading-hierarchy-lint` |
| `"slide_style_qa"` | `ops-slide-deck-style-bounds` |
| `"pdf_tab_order"` | `ops-pdf-acroform-tab-order` |
| `"pdf_redact_scan"` | `ops-pdf-redaction-leak-scan` |
| `"docx_tbl_widths"` | `ops-docx-table-column-width-qa` |
| `"doc_fig_tbl_ref"` | `ops-doc-crossref-figure-table` |
| `"docx_footnotes"` | `ops-docx-footnote-numbering-qa` |
| `"slide_a11y_qa"` | `ops-slide-accessibility-order` |
| `"pct_sum_qa"` | `ops-spreadsheet-percent-sum-qa` |
| `"cost_tree_rollup"` | `ops-csv-hierarchy-rollups` |
| `"lease_sqft_alloc"` | `ops-office-lease-sqft-allocate` |
| `"catering_perdiem"` | `ops-office-catering-perdiem-calc` |
| `"timesheet_util"` | `ops-timesheet-billable-util` |
| `"pricing_tier_qa"` | `ops-proposal-pricing-tier-check` |

## Example 1

Input:
{"docx_footnotes":{"markers":[1,2,3],"definitions":[1,2,3]}}

Output:
{"handler":"ops-docx-footnote-numbering-qa","input":{"docx_footnotes":{"markers":[1,2,3],"definitions":[1,2,3]}}}

## Example 2

Input:
{"docx_tbl_widths":{"page_width_twips":11906,"margin_left_twips":1134,"margin_right_twips":1134,"tables":[{"table_id":"T0","grid_cols_twips":[3000,3500]}]}}

Output:
{"handler":"ops-docx-table-column-width-qa","input":{"docx_tbl_widths":{"page_width_twips":11906,"margin_left_twips":1134,"margin_right_twips":1134,"tables":[{"table_id":"T0","grid_cols_twips":[3000,3500]}]}}}
