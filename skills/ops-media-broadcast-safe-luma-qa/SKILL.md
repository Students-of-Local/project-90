---
name: ops-media-broadcast-safe-luma-qa
description: Route unstructured operational memos to 1 of 17 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Video signalstats YMIN/YMAX/SATMAX dump to broadcast Rec.709 legal QA | `ops-media-broadcast-safe-luma-qa` |
| Color-grading .cube 3D LUT file to LUT_3D_SIZE count & float bounds QA | `ops-media-color-lut-cube-lint` |
| MPEG-DASH .mpd XML manifest to timeline continuity & bandwidth audit | `ops-media-dash-mpd-segment-qa` |
| Chapter timestamps + disc FPS to frame-accurate Blu-ray/MKV chapter XML | `ops-media-dvd-blu-chapter-xml` |
| Ebook cover image specs CSV vs KDP/Apple/Draft2Digital rules to QA JSON | `ops-media-ebook-cover-aspect-qa` |
| Photo EXIF/IPTC dump + photographer roster to missing-credit audit | `ops-media-exif-iptc-credit-sync` |
| Edit timecode notes + clip FPS to valid CMX 3600 EDL cut sheet | `ops-media-fcpxml-resolve-edl` |
| Timestamped chapter list + media ms duration to valid FFMETADATA1 file | `ops-media-ffmpeg-chapter-ffmeta` |
| Clip list ffprobe JSON to codec, pix_fmt & sample-rate concat blockers | `ops-media-ffmpeg-concat-probe-qa` |
| Print PDF pdffonts table dump to unembedded & Type3 font preflight QA | `ops-media-font-embed-pdf-preflight` |
| Source video WxH + target ratios (16:9/9:16/1:1) to even ffmpeg crop | `ops-media-video-aspect-crop-plan` |
| ffprobe video/audio stream timestamps to >40ms A/V skew & drift audit | `ops-media-video-audio-av-sync` |
| Target video WxH + logo PNG WxH + corner % to safe ffmpeg overlay expr | `ops-media-video-watermark-coords` |
| WebVTT captions to <=42 char/line, <=2 lines & <=20 CPS re-wrap plan | `ops-media-vtt-line-wrap-cps` |
| Master English SRT vs localized SRT tracks to cue-count & time drift | `ops-media-youtube-srt-multi-lang` |
| Camera codec Mbps + shoot hours + backup copies to exact TB storage plan | `video-storage-bitrate-calc` |
| Draft YouTube title, description, chapters & tags to upload-policy JSON | `youtube-chapters-tags-lint` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
