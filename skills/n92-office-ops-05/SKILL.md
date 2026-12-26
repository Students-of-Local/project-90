---
name: n92-office-ops-05
description: Route docs schema, YAML frontmatter, wiki orphan, PDF TOC, RSS/Atom, ORCID, footnote, SEO meta, and PR release-note memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| JSON Schema draft-07/2020-12 file to Markdown property reference table | `ops-docs-jsonschema-doc-tables` |
| Multi-author CMS Markdown posts to dup-slug, tag-enum & date-order lint | `ops-docs-yaml-frontmatter-slugs` |
| Obsidian/Notion Markdown vault to zero-inbound orphans & broken wikilinks | `ops-docs-internal-wiki-orphans` |
| Book printed TOC text vs extracted PDF page headings to page-number QA | `ops-docs-pdf-toc-page-parity` |
| Whitepaper draft numbers vs research JSON tables to stat-parity audit | `ops-docs-whitepaper-stat-ground` |
| Docs SDK code snippets vs test-suite manifest to untested-snippet audit | `ops-docs-sdk-snippet-compile-map` |
| KB articles metadata (last_reviewed, owner) to >180-day stale review CSV | `ops-docs-knowledge-base-stale-age` |
| Generated blog feed.xml/atom.xml to RFC 4287 schema, GUID & date-sort QA | `ops-docs-rss-atom-feed-lint` |
| Mixed curly quotes & NBSP chars in technical Markdown to clean ASCII text | `ops-docs-markdown-smartquotes-fix` |
| Patent specification text vs figure callout list to unmatched numeral QA | `ops-docs-patent-spec-part-nums` |
| PRD Markdown requirements to unique REQ-NNN IDs & priority-enum audit | `ops-docs-product-spec-req-ids` |
| Step-by-step tutorial Markdown to sequential numbering & file-path parity | `ops-docs-tutorial-step-continuity` |
| Historical Markdown newsletter issues to chronological archive INDEX.md | `ops-docs-newsletter-archive-index` |
| Slide deck Markdown + speaker notes to printable handout Markdown | `ops-docs-slide-handout-markdown` |
| Sample CSV + column metadata JSON to Markdown data-dictionary spec | `ops-docs-csv-data-dictionary-gen` |
| README Quickstart commands vs package.json/Makefile to drifted script QA | `ops-docs-readme-quickstart-test` |
| Multi-author manuscript metadata CSV to ORCID checksum & affiliation map | `ops-docs-academic-author-orcid` |
| Markdown [^ref] footnotes to orphan-marker & sequential-number tidy plan | `ops-docs-markdown-footnote-tidy` |
| CMS meta-title & meta-description CSV to char-bounds & dup-meta audit | `ops-docs-seo-meta-char-bounds` |
| Merged PR JSON list + section labels to grouped Markdown release notes | `ops-docs-release-notes-pr-link` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
