# Support Brief Copier Card

Use this skill when the user gives one short support, tier, trial or commerce brief with four lines.
Copy the brief into a two-key JSON card. A deterministic renderer parses the copied lines and
produces the exact severity tier, report, rate, audit, payout or canonical artifact.

## Output contract

Return exactly one JSON object with two keys: task_id and lines.
task_id: copy the value after Task:.
lines: copy the four brief lines verbatim, in order, including the Task line.
Keep every label, its separator and the text after it exactly as printed.
Do not summarize, reorder, translate, join or split lines.
Do not add commands, comments, extra keys or markdown fences.
Do not compute the answer yourself. The renderer owns every number, date and verdict.
Start the reply with the opening brace and end it with the closing brace.

## Brief shape

Line 1 holds Task: and a short cue.
Line 2 holds Entity: a name, a pipe, Date: and an ISO date.
Line 3 holds one parameter key plus its k=v pairs separated by semicolons.
Line 4 holds one record key plus three rows separated by semicolons.
A space separates fields inside one record row.

## Task table

| task_id | cue |
| --- | --- |
| cx-ticket-sev-priority-score | Ticket severity tier |
| cx-ticket-transfer-pingpong | Transfer ping-pong audit |
| cx-tier-cap-upgrade-trigger | Cap hit upgrade CVR |
| cx-tier-feature-adoption-pct | Tier feature adoption |
| cx-tier-gm-cac-payback-calc | GM CAC payback |
| cx-tiered-promo-monotonic-check | Tiered promo monotonic |
| cx-tiktok-shop-feed-lint | TikTok feed lint |
| cx-title-persona-level-map | Title persona mapping |
| cx-tradein-grade-payout-calc | Trade-in grade payout |
| cx-triage-sla-latency-audit | Triage SLA latency |
| cx-trial-extend-bill-date | Trial bill date shift |
| cx-trial-promo-workspace-abuse | Trial promo abuse |
| cx-ttfi-integration-drop-calc | OAuth TTFI drop |
| cx-ttv-signup-to-aha-calc | Signup to aha TTV |
| cx-ugc-rights-expiry-tracker | UGC rights expiry |
| cx-ui-state-matrix-prd-qa | UI state matrix audit |
| cx-unit-price-per-pack-calc | Unit price per pack |
| cx-upc-e-expand-verify | UPC-E barcode expand |
| cx-upsell-compat-rule-verify | Upsell compat audit |
| cx-url-slash-case-canon-audit | URL slash case canon |

## Copy rules

1. Copy the Task line first, then the other three lines in the order printed.
2. Never change case, spelling, spacing, punctuation, digits or separators.
3. Never merge two brief lines or drop a record row.
4. Copy the parameter key and the record key as printed, then stop.
5. If a required line is missing, still copy what is present and let the renderer return the rule.
6. On a FIX line, repair only the named rule and resend the whole card.
7. NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Schema

Output one JSON object with keys task_id and lines; task_id is one of the twenty table ids and lines holds 2 to 16 strings.
