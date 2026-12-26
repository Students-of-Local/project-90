---
name: n92-office-ops-06
description: Route policy docs, HTML outlines, SRT/ASS captions, audio loudness, HLS, RSS, zine & clip-cut memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Office Ops 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Security policy Markdown headings vs SOC2/ISO controls to coverage JSON | `ops-docs-policy-compliance-map` |
| Static docs HTML DOM dump to single-h1, heading-order & ARIA landmark QA | `ops-docs-html-heading-outline` |
| MkDocs/Docusaurus/GitHub callout blocks to unclosed & type-enum lint | `ops-docs-markdown-admonition-lint` |
| Prompt-template Markdown library to YAML schema & var-match audit | `ops-docs-prompt-library-schema` |
| SRT subtitle file to overlapping timecode, sequence & duration bounds QA | `ops-media-srt-overlap-gap-lint` |
| ASS/SSA subtitle script to undefined style, brace-tag & collision QA | `ops-media-ass-style-tag-audit` |
| Raw diarized ASR transcript to merged speaker turns & monotonic cues | `ops-media-transcript-diarize-clean` |
| ffmpeg silencedetect log + clip duration to keep-interval concat list | `ops-media-silence-trim-cutlist` |
| Batch episode ebur128 JSON stats to -16/-19 LUFS & -1.0 dBTP pass/fail | `ops-media-lufs-truepeak-qa` |
| Podcast chapter CSV + MP3 duration ms to ID3v2 CHAP/CTOC frame spec | `ops-media-podcast-id3-chapter-map` |
| ffmpeg astats channel dump to 0dBFS clipping, silence & phase audit | `ops-media-audio-clipping-audit` |
| HLS master & media .m3u8 playlists to targetduration & codec QA JSON | `ops-media-hls-m3u8-variant-lint` |
| Multi-cam shoot ffprobe JSON dump to mixed-FPS & VFR conform report | `ops-media-frame-rate-conform-check` |
| Podcast RSS XML enclosures vs CDN file byte-sizes to length-drift QA | `ops-media-rss-enclosure-head-qa` |
| Audiobook chapter timings + retail rules to <=5-minute sample cutlist | `ops-media-audiobook-retail-sample` |
| Caption SRT with variant speaker tags to canonical roster prefix SRT | `ops-media-srt-speaker-prefix-norm` |
| Raw ASR episode transcript vs glossary to proper-noun spelling fix log | `ops-media-podcast-transcript-diff` |
| Booklet PDF page-count manifest to signature-4 padding & creep calc | `ops-media-zine-page-pad-four` |
| Mic track astats dump to DC bias, asymmetric headroom & noise-floor QA | `ops-media-audio-dc-offset-check` |
| Podcast transcript + highlight timestamps to <=60s social clip cutlist | `ops-media-podcast-guest-clip-cut` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
