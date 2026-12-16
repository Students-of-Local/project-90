---
name: ops-csv-pivot-spec-tieout
description: Route one office spreadsheet, pivot, FX, KPI, retention, procurement, or calendar operations JSON specification (15 standards) into a two-key JSON envelope with handler first and input second.
---

# Office Pivot, Calendar, Procurement & KPI Operations Suite (15 Standards)

Return one JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"csv_pivot_tieout"` | `ops-csv-pivot-spec-tieout` |
| `"merged_unfill"` | `ops-xlsx-merged-cell-unfill` |
| `"xlsx_cond_fmt"` | `ops-xlsx-conditional-fmt-diff` |
| `"header_syn_norm"` | `ops-table-header-dedupe-norm` |
| `"pto_coverage"` | `ops-roster-pto-coverage-check` |
| `"expense_fx_conv"` | `ops-expense-fx-rate-convert` |
| `"lms_comp_qa"` | `ops-training-lms-completion-qa` |
| `"handbook_diff"` | `ops-handbook-policy-diff-index` |
| `"po_grn_match"` | `ops-procurement-po-grn-match` |
| `"runbook_escal"` | `ops-runbook-escalation-matrix` |
| `"archive_retent"` | `ops-archive-retention-purge-plan` |
| `"kpi_mom_yoy"` | `ops-kpi-scorecard-yoy-mom` |
| `"room_av_inv"` | `ops-meeting-room-av-inventory` |
| `"ical_busy_merge"` | `ops-calendar-ical-busy-merge` |
| `"visitor_log_qa"` | `ops-office-badge-visitor-log` |

## Example 1

Input:
{"merged_unfill":{"fill_cols":[0],"rows":[["East","Jan",5],["","Feb",8]]}}

Output:
{"handler":"ops-xlsx-merged-cell-unfill","input":{"merged_unfill":{"fill_cols":[0],"rows":[["East","Jan",5],["","Feb",8]]}}}

## Example 2

Input:
{"ical_busy_merge":{"window_start_min":480,"window_end_min":720,"events":[{"id":"m1","start_min":540,"end_min":600,"transparent":false}]}}

Output:
{"handler":"ops-calendar-ical-busy-merge","input":{"ical_busy_merge":{"window_start_min":480,"window_end_min":720,"events":[{"id":"m1","start_min":540,"end_min":600,"transparent":false}]}}}
