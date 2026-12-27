---
name: n94-general-ops-17
description: Route bill diff, municipal bail, NARA GRS, PRA OMB, Gherkin, canary gate, OCI bloat, soak leak, HOA reserve, CRM hygiene, robotic vision, remote sensing, psychrometric dewpoint, vital stats, and public health memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 17

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Legislative bill XML/HTML strike/underline tags to net statutory delta | `leg-bill-text-amendment-diff` |
| Municipal court citation, bail & disposition CSV to ledger reconciliation | `leg-municipal-bail-forfeit-tie` |
| Agency record series inventory CSV to NARA General Records Schedule map | `leg-nara-grs-retention-map` |
| Agency public-facing forms inventory to Paperwork Reduction Act OMB audit | `leg-pra-omb-control-expiry` |
| Test-case CSV/table to syntactically valid Gherkin .feature file | `gherkin-feature-gen` |
| Canary vs baseline metrics CSV + step thresholds to promote/rollback JSON | `sw-qa-canary-progression-gate` |
| Base vs PR OCI image layer size JSON to MB delta & unexpected-pkg gate | `sw-qa-container-image-bloat-gate` |
| Long-run soak test RSS/heap telemetry CSV to linear leak-slope verdict | `sw-qa-soak-memory-slope-audit` |
| Building capital-component CSV (useful life & cost) to 10-yr reserve plan | `hoa-reserve-study-rollup` |
| Open opportunities CSV to stale-stage, past-close-date & missing-field audit | `crm-pipeline-hygiene` |
| Program complex robotic systems, such as vision systems | `onet-16577-program-complex-robotic-vision` |
| Develop specialized computer software routines to customize and integrate image analysis | `onet-16984-develop-specialized-computer-software-routines` |
| Verify integrity and accuracy of data contained in remote sensing image analysis systems | `onet-16986-verify-integrity-accuracy-data-contained` |
| Adjust remotely sensed images for optimum presentation by using software to select image displays | `onet-16997-adjust-remotely-sensed-images-optimum` |
| Compile and format image data to increase its usefulness | `onet-18265-compile-format-image-data-increase` |
| Dry-bulb temp, RH% & pressure to Tetens/Buck dew-point & enthalpy | `std-psychrometric-dewpoint-rh` |
| Collect information from individuals to compile vital statistics about the general health of community members | `onet-19040-collect-individuals-compile-vital-statistics` |
| Develop plans or formal contracts for individuals, families, or community groups to improve overall health | `onet-19041-develop-plans-formal-contracts-individuals` |
| Report incidences of child or elder abuse, neglect, or threats of harm to authorities, as required | `onet-19042-report-incidences-child-elder-abuse` |
| Develop educational materials and programs for community agencies, local government, and state government | `onet-20235-develop-educational-programs-community-agencies` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
