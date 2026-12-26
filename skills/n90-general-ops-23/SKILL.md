---
name: n90-general-ops-23
description: Route spoken capture, field log & media production memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 23

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Spoken capture memo to tagged Obsidian/Notion inbox Markdown note | `voice-bookmark-idea-inbox` |
| Spoken appointment note to valid RFC 5545 .ics invite (LFM3-Omni-2B) | `voice-calendar-ics` |
| Spoken shopping memo to aisle-grouped grocery JSON (LFM3-Omni-2B) | `voice-grocery-list` |
| Spoken lab/field observation to structured timestamped log row | `voice-lab-observation` |
| Spoken property/equipment walkthrough to pass/fail defect JSON | `voice-inspection-checklist` |
| Spoken study note dictation to clean Anki TSV flashcards | `voice-flashcard-anki` |
| Spoken QA bug note to Steps/Expected/Actual JSON (LFM3-Omni-2B) | `voice-bug-report` |
| Post-call voice recap to structured CRM activity JSON | `voice-crm-call-log` |
| Spoken gym/run log to structured sets/reps/weight CSV | `voice-workout-log` |
| Spoken work-block note to billable timesheet CSV row | `voice-time-entry` |
| Spoken stock/shelf count to SKU-validated cycle-count CSV | `voice-inventory-count` |
| Analyze and maintain data logs for audio-visual activities | `onet-18652-analyze-maintain-data-logs-audio` |
| Write and edit video and scripts for broadcasts | `onet-20889-write-edit-video-scripts-broadcasts` |
| Create sketches and diagrams, by hand or computer software, to depict crime scenes | `onet-21037-create-sketches-diagrams-hand-computer` |
| Review written, audio, or video copy, and correct errors in content, grammar, or punctuation | `onet-22638-review-written-audio-video-copy` |
| Organize and maintain compliance, license, and warranty information related to audio and video facilities | `onet-4004-organize-maintain-compliance-license-warranty` |
| Create musical instrument digital interface programs for music projects, commercials, or film postproduction | `onet-7731-create-musical-instrument-digital-interface` |
| Verify accuracy of transcripts | `onet-8662-verify-accuracy-transcripts-checking-copies` |
| Record symbols on computer storage media and use computer aided transcription to translate and display them as text | `onet-8663-record-symbols-computer-storage-media` |
| Develop set designs, based on evaluation of scripts, budgets, research information, and available locations | `onet-9289-develop-set-designs-evaluation-scripts` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
