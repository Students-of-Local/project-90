---
name: n92-cx-crm-02
description: Route product ops, feature-flag DAGs, release parity, usage billing & UX/i18n memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Cx Crm 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Feature-flag prerequisite dependency JSON to cycle & contradictory rollout QA | `cx-flag-dependency-dag-check` |
| Merged feature PRs CSV vs customer-facing release notes Markdown to miss check | `cx-release-notes-pr-coverage` |
| API v1->v2 OpenAPI diff vs developer changelog Markdown to undocumented break | `cx-changelog-openapi-parity` |
| Beta feature telemetry, support tickets & docs checklist to GA readiness score | `cx-beta-to-ga-readiness-qa` |
| Canary vs baseline SLO error-budget burn-rate (1h/6h) JSON to auto-abort gate | `cx-canary-burn-rate-halt-gate` |
| Multi-language SDK release manifest (npm/PyPI/crates/Go) to SemVer & SHA QA | `cx-sdk-release-pkg-parity` |
| Production hotfix release tag commits vs main branch history to regression QA | `cx-hotfix-branch-parity-qa` |
| Org-level workspace usage & active collaborator CSV to Product-Qualified score | `cx-pqa-multiuser-score-calc` |
| Historical customer seat & API-unit CSV + hybrid price model to ARR simulator | `cx-hybrid-seat-usage-sim` |
| Paid add-on module purchase log vs bundled Enterprise tier upgrades to diff | `cx-addon-attach-cannibal-calc` |
| AI feature token logs + credit-pack pricing JSON to per-action margin & burn | `cx-ai-credit-burn-margin-calc` |
| Raw usage meter log + billing unit rules (1k-req / GB-hr / active-seat) to bill | `cx-billing-unit-round-sim` |
| Active SaaS accounts + renewal notice rules to compliant price-hike date CSV | `cx-price-hike-notice-cohort` |
| Numbered PRD requirements (REQ-01..N) + QA test-plan CSV to 100% trace matrix | `cx-prd-req-test-trace-map` |
| Open/closed card-sorting participant JSON to pairwise similarity % matrix | `cx-cardsort-ia-matrix-calc` |
| Figma library component/variant export vs Storybook registry JSON to parity diff | `cx-figma-code-component-diff` |
| Product UI EN/DE/FR/JA/AR i18n JSON bundles to ICU syntax & UI overflow check | `cx-i18n-icu-length-overflow` |
| Product/Architecture RFC & ADR Markdown docs to required section & owner lint | `cx-adr-rfc-section-lint` |
| Canny, Intercom, Slack & Gong feature requests CSV to canonical theme rollup | `cx-voc-multichannel-dedupe` |
| Closed-lost & churned exit-survey feature gaps + ARR CSV to lost-ARR ranking | `cx-feature-churn-arr-tally` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
