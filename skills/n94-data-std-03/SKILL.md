---
name: n94-data-std-03
description: Route email dedupe, env parity, OPML, filename sanitize, LFS, i18n, MBOX, JSCalendar, Markdown, Notion, and Obsidian audit memos to 1 of 20 deterministic workflows.
---

# N94 Data Std 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-folder .eml header export deduped by Message-ID & body hash | `std-email-eml-dedupe-message-id` |
| dev/staging/prod .env.example & values.yaml key-parity diff matrix | `std-env-config-matrix-parity` |
| Feed subscription list + fetch status log to 301/410 & dup cleanup | `std-feed-opml-dead-duplicate-map` |
| Arbitrary filenames normalized for Windows, macOS & Linux path safety | `std-filenames-cross-os-sanitize` |
| Indented ASCII directory tree spec parsed to canonical POSIX paths | `std-folder-tree-ascii-to-manifest` |
| Font metadata dump (OTF/TTF/WOFF2) audited for duplicates & license | `std-font-otf-ttf-inventory-lint` |
| Frictionless datapackage.json + CSV resources verified for bytes/SHA256 | `std-frictionless-zip-bundle-pack` |
| Repo file sizes + .gitattributes audited for untracked Git LFS blobs | `std-git-lfs-pointer-manifest` |
| Repo branch & tag inventory triaged into merged/stale vs active plan | `std-git-tag-branch-stale-triage` |
| File inventory (dev, inode, size, sha256) to true hardlink savings | `std-hardlink-dedupe-savings-plan` |
| Base en.json vs target locale JSONs audited for keys & {var} parity | `std-i18n-locale-key-diff-audit` |
| Maildir/MBOX header & attachment dump to domain & byte-reclaim audit | `std-imap-mbox-folder-size-audit` |
| RFC 8984 JSCalendar JSON <-> RFC 5545 iCalendar VEVENT converter | `std-jscalendar-rfc8984-convert` |
| Test golden JSON outputs canonicalized with volatile UUID/date masks | `std-json-golden-snapshot-canonical` |
| Multi-file Markdown docs audited for duplicate anchors & bad fragments | `std-markdown-slug-heading-collide` |
| Video library paths paired with .srt/.vtt ISO 639-2 language subs | `std-media-subtitle-lang-pair-match` |
| Workspace package manifests resolved into internal dependency DAG | `std-monorepo-workspace-graph` |
| Notion Markdown/CSV export tree cleaned of 32-hex UUID filename tails | `std-notion-export-uuid-strip` |
| Markdown note graph ([[wikilinks]] & paths) to broken/orphan report | `std-obsidian-backlink-orphan-map` |
| Obsidian vault Markdown YAML frontmatter validated against schema | `std-obsidian-yaml-frontmatter-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
