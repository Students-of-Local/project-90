---
name: n92-office-ops-04
description: Route internal comms, docs parity, OpenAPI examples, redirect maps & runbook safety memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Incident tabletop & fire-drill timestamp CSV to step-SLA scorecard JSON | `ops-comms-emergency-drill-log` |
| Subscriber product-interest CSV + release tags to targeted send slices | `ops-comms-changelog-subscriber-seg` |
| Conference dial-in bridge table CSV to duplicate PIN & expired room QA | `ops-comms-audio-bridge-pin-audit` |
| Contributor PR/issue bounty CSV to tier payout & duplicate-claim audit | `ops-comms-community-bounty-tally` |
| Journalist media list CSV + bounce log to beat-grouped deliverable roster | `ops-comms-press-distribution-clean` |
| Retrospective dot-vote export CSV to budget-verified ranked action table | `ops-comms-team-retro-vote-sum` |
| mkdocs.yml navigation tree vs docs folder to orphan & missing-file audit | `ops-docs-mkdocs-nav-sync` |
| Sphinx reStructuredText files to underline-length & broken :ref: audit | `ops-docs-rst-directive-lint` |
| MDX content collection vs schema JSON to missing field & bad-slug report | `ops-docs-mdx-frontmatter-schema` |
| English source docs vs localized doc trees to missing-page & heading drift | `ops-docs-i18n-locale-parity` |
| Built docs HTML paths vs sitemap.xml to missing & noindex page audit | `ops-docs-sitemap-docs-coverage` |
| Markdown headings + title/sentence-case rules to style-violation report | `ops-docs-heading-case-style-lint` |
| Blog & KB Markdown posts to exact word count & 220-WPM reading-time CSV | `ops-docs-word-count-reading-time` |
| OpenAPI 3.x YAML examples vs component schemas to failing-example audit | `ops-docs-openapi-example-valid` |
| Policy & brief footnotes text to Bluebook reporter & Id./supra ref audit | `ops-docs-legal-citation-bluebook` |
| JATS journal XML manuscript to xref target, table-id & ORCID audit JSON | `ops-docs-jats-xml-article-qa` |
| Book manuscript chapter files + target word contract to variance CSV | `ops-docs-book-chapter-word-budget` |
| Old vs new KB URL paths + redirect CSV to 404 gaps & redirect-loop QA | `ops-docs-kb-redirect-map-verify` |
| Technical prose + banned-jargon rules JSON to line-cited lint report | `ops-docs-vale-passive-cliche-qa` |
| Ops runbook shell code blocks to unquoted var & curl-pipe-sh risk audit | `ops-docs-runbook-command-safety` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
