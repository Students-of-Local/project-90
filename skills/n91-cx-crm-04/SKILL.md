---
name: n91-cx-crm-04
description: Route product experimentation, A/B testing, roadmap hygiene, and feature-flag audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 CX CRM 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Storefront PDP/PLP HTML head tags to hero-LCP preload & font-display swap QA | `cx-ecom-lcp-preload-font-qa` |
| Hreflang XML sitemap annotations vs HTML head alternate links to conflict diff | `cx-hreflang-xml-vs-html-diff` |
| Jira/Linear open issues CSV to >90d stale backlog & unlinked-epic orphan QA | `cx-backlog-stale-orphan-audit` |
| Sprint candidate backlog CSV to Fibonacci scale lint & >8-pt story split QA | `cx-story-point-fib-split-qa` |
| Sprint retrospective action-items CSV across squads to overdue & closure rate | `cx-retro-action-completion-tie` |
| Quarterly company OKRs + active roadmap Epics CSV to orphan-OKR & rogue-work | `cx-okr-roadmap-link-coverage` |
| Quarterly roadmap initiative assignments CSV to over-allocated specialist QA | `cx-squad-doublebook-conflict` |
| Deprecated feature usage log + customer ARR CSV to sunset ARR-at-risk rollup | `cx-sunset-arr-exposure-audit` |
| Experiment feature-arm conversion counts to Wilson 95% CI & lift bounds JSON | `cx-ab-prop-ztest-wilson-ci` |
| A/B user-level revenue/session CSV to Winsorized p99 Welch t-test & CI JSON | `cx-ab-welch-ttest-aov-calc` |
| Multi-variant / multi-metric experiment p-values to Benjamini-Hochberg FDR q | `cx-ab-fdr-bh-pvalue-adjust` |
| A/B experiment guardrail CSV (p95 latency, crash %, refund %) to ship/block QA | `cx-ab-guardrail-noninferior` |
| Experiment platform namespace hash-bucket configs to <=100% traffic & overlap | `cx-exp-layer-traffic-cap-100` |
| Experiment A/B counts segmented by iOS/Android/Web to Simpson's paradox alert | `cx-ab-simpson-segment-check` |
| Product metric baseline, MDE, daily DAU & arm split to required test runtime | `cx-ab-power-runtime-days` |
| Scheduled concurrent product experiments JSON to same-route/component clash | `cx-exp-dom-overlap-conflict` |
| Long-term 5% global product holdback cohort CSV to 6-mo cumulative revenue lift | `cx-holdback-ltv-lift-tracker` |
| Experiment pre-registration spec vs final readout doc to HARKing metric drift | `cx-exp-prereg-kpi-audit` |
| LaunchDarkly/Statsig feature-flag rule trees JSON to shadowed & dead clauses | `cx-flag-targeting-dead-rule` |
| Retired feature-flag removal git diff + flag key to dead-branch verify QA | `cx-flag-cleanup-pr-diff-qa` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
