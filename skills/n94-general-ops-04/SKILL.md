---
name: n94-general-ops-04
description: N94 General Ops 04
---

# N94 General Ops 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| SOP document revision-history tables to monotonic version & signoff QA | `ops-docs-sop-version-history-qa` | `versions, signed` |
| Transcript + guest links to structured episode show-notes Markdown | `podcast-shownotes-gen` | `guest, links` |
| Company/project metadata to standardized boilerplate & fact-sheet JSON | `press-kit-fact-sheet` | `org, founded` |
| README Markdown + repo files to broken-badge & link audit JSON | `readme-badge-audit` | `badges, broken` |
| Changelog to char-bounded release post | `release-post` | `title, cap` |
| Article body to bounded SEO/OG frontmatter | `seo-frontmatter-gen` | `headline, max_len` |
| Report Markdown to bounded slide-deck JSON (max bullets & words/slide) | `slide-deck-outline-json` | `slides, max_b` |
| Docs folder + brand glossary to forbidden/preferred term diff JSON | `style-guide-term-lint` | `terms, banned` |
| Timestamped transcript to chapter markers | `transcript-chapters` | `marks` |
| Game night play-log CSV to player win-rates, H-index & avg duration JSON | `boardgame-playlog-stats` | `wins, plays` |
| Historical eBird life-list CSV vs new trip sightings to lifer & year diff | `ops-hobby-bird-life-list-diff` | `life, trip` |
| Multi-player boardgame match scores CSV to Buchholz/SoS tiebreaker table | `ops-hobby-boardgame-swiss-tourney` | `opps` |
| Club game night results CSV (Win/Loss/Draw) to Elo ladder & decay CSV | `ops-hobby-dice-bag-club-ladder` | `rating, delta` |
| Hobby paint inventory hex/RGB CSV vs target swatch to CIELAB Delta-E | `ops-hobby-miniature-paint-match` | `rgb_a, rgb_b` |
| Speedcubing solve times CSV (with +2/DNF) to WCA Ao5/Ao12 trimmed mean | `ops-hobby-rubiks-wca-avg-ao5` | `times_ms` |
| CSAT/NPS survey comments to allowed theme & driver taxonomy CSV | `csat-verbatim-tagger` | `tags, allowed` |
| Open helpdesk tickets CSV to <24h/1-3d/3-7d/7d+ aging & owner rollup | `support-backlog-age-buckets` | `ages_hr` |
| Repo metadata & authors to valid CITATION.cff | `repo-citation-cff` | `title, ver, authors` |
| Commit log to deterministic SemVer bump & next tag | `semver-bump-calc` | `ver, commits` |
| Keep-a-Changelog Markdown + tag list to verified GitHub compare links | `semver-changelog-links` | `prev_tag, cur_tag` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug. Check the `Keys` column to confirm the row matches the bullets.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `). If a bullet value is `""`, emit `""` verbatim (never copy the Subject title).
3. Never invent keys. Omit any absent bullet completely. Output empty `fields: {}` only when zero bullets appear below the Subject.
4. Exact JSON types: unquoted positive or negative integers (`18`, `-5`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans; quoted strings (`"a|b"`) -> plain JSON string with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
