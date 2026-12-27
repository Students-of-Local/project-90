---
name: n95-text-cleanup-01
description: Route audio stem, SFX QA, OCR triage, redaction leak, DICOM PHI, CNC lint/cycle time, ISO clause, O*NET media/survey, alt-text, and hero WebP memos to 1 of 17 workflows.
---

# N95 Text Cleanup 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Bullet Keys |
| --- | --- | --- |
| DAW bounced audio stems to BPM/Key/Group standardized rename plan | `audio-stem-rename-plan` | `group, part, bpm, key` |
| Audio SFX folder + ffprobe stats to naming, 48kHz & loop-tail QA | `game-sfx-bank-naming-qa` | `rate_hz, ch, peak_db` |
| ALTO/hOCR OCR XML batch to low-confidence & blank-page QA queue JSON | `leg-ocr-alto-lowconf-triage` | `confs, min_conf` |
| Post-redaction TIFF/PDF production batch + OCR check to blackbox-leak QA | `leg-redaction-ocr-leak-verify` | `regions, hits` |
| DICOM metadata pixel-overlay / secondary-capture PHI risk flagger | `med-dicom-burnin-ocr-phi-check` | `sop, burned` |
| 3-axis/5-axis Fanuc/Haas CNC program to rapid-Z crash & spindle lint | `mfg-cnc-gcode-crash-safety-lint` | `z_mm, r_mm, spindle` |
| NC toolpath G00/G01/G02/G03 blocks + machine rapids/ATC sec to exact cycle time | `mfg-cnc-toolpath-cycletime` | `dist_mm, feed_mm, atc_s` |
| Internal quality audit findings to ISO 9001 / AS9100 / IATF clause & closure | `mfg-iso9001-iatf-clause-map` | `clause, sev` |
| Create sketches, profiles, or likenesses of posed subjects or photographs | `onet-10999-create-sketches-profiles-likenesses-posed` | `subject, medium` |
| Select digital images for printing, specify number of images to be printed, and direct to printer | `onet-19484-select-digital-images-printing-specify` | `img_id, copies` |
| Examine drawings, negatives, or photographic prints to determine coloring, shading, accenting | `onet-19491-examine-drawings-negatives-photographic-prints` | `frame, tone` |
| Analyze survey reports, maps, drawings, blueprints, aerial photography, or other topographical or geologic data | `onet-20492-analyze-survey-reports-maps-drawings` | `elevs, datum` |
| Examine and analyze data from ground surveys, reports, aerial photographs | `onet-3520-examine-analyze-data-ground-surveys` | `pts, scale` |
| Read and interpret engineering drawings, diagrams, instructions, or specifications to determine needed repairs | `onet-8443-read-interpret-engineering-drawings-diagrams` | `dwg, tol_um` |
| Maintain daily logs and supplement inspection records with photographs | `onet-870-maintain-daily-logs-supplement-inspection` | `day_id, photos` |
| Docs Markdown image embeds to empty alt-text & missing-caption audit | `ops-docs-technical-diagram-alt` | `tag_alt, cap_ok` |
| Article media inventory CSV to >200KB hero image & legacy-format audit | `ops-media-newsletter-hero-webp` | `name, kb, ext` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug verbatim (never shorten or guess from a partial keyword).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `). Copy quoted string values verbatim including exact case, empty strings `""`, hyphens, and `-5|15|0` pipe order.
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output `{}` only when ZERO bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`48000`, `120`, `-3`, `-8`) -> bare JSON numbers with NO quotes (NEVER `"-3"` or `"48000"`); `true`/`false` -> booleans.
   - Quoted strings (`"10|20|30"`, `"-10|0|10"`, `""`) -> JSON strings with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never drop `-` or change case).
5. Disambiguation: `"rapid-Z crash"` -> `mfg-cnc-gcode-crash-safety-lint`; `"exact cycle time"` -> `mfg-cnc-toolpath-cycletime`; `"low-confidence"` -> `leg-ocr-alto-lowconf-triage`; `"blackbox-leak"` -> `leg-redaction-ocr-leak-verify`; `"survey reports"` -> `onet-20492-analyze-survey-reports-maps-drawings`; `"ground surveys"` -> `onet-3520-examine-analyze-data-ground-surveys`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
