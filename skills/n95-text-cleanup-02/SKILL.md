---
name: n95-text-cleanup-02
description: Route photo filing, launch agent audit, SSH client config/known_hosts, OCR bbox, Paperless, ALTO, drill table, XMP, cue sheet, NC curve, license, screenshot, and lip-sync memos to 1 of 17 workflows.
---

# N95 Text Cleanup 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Mixed photos & document scans to dated folder plan | `photo-doc-filer` |
| macOS launchctl list + macOS launch agent plist to orphan/exit audit | `sec-macos-launchagent-log` |
| macOS SSH client config to UseKeychain & IdentityAgent audit | `sec-macos-ssh-keychain-cfg` |
| Document OCR word-bbox JSON to page bounds & overlap audit | `sec-ocr-layout-bbox-bounds` |
| Paperless-ngx Compose + env to OCR lang, Redis & export audit | `sec-paperless-ngx-ocr-plan` |
| Multi-hop bastion host spec to hardened SSH client config ProxyJump | `sec-ssh-agent-proxyjump` |
| SSH known_hosts file to weak-RSA, duplicate & hash audit | `sec-xplat-ssh-knownhosts-clean` |
| ALTO XML digitized-page OCR parsed to textlines, bboxes & WC scores | `std-alto-xml-ocr-word-extract` |
| Excellon CNC / PCB drill .drl tool table & XY hit count JSON | `std-excellon-nc-drill-tool-extract` |
| RAW/JPEG photo & .xmp sidecar tree reconciled for orphans & time drift | `std-exif-sidecar-xmp-pair-match` |
| Audio .cue sheet + WAV duration checked for 75-fps MM:SS:FF bounds | `std-music-cue-sheet-track-split` |
| Octave-band dB spectrum (63Hz-8kHz) to ANSI S12.2 noise criterion rating | `std-octave-band-nc-curve-rating` |
| SSH client config host stanzas audited for shadowed wildcards & dupes | `std-ssh-config-host-dedupe-lint` |
| Used stock/CC media manifest to compliant credits & license-gap report | `stock-license-attribution` |
| App Store / Play screenshot dimensions dump to exact device-size QA | `store-screenshot-spec-qa` |
| Dialogue audio durations + phoneme/viseme tracks to clip-overrun QA | `sw-game-lipsync-viseme-duration` |
| Fastlane Framefile.json + localized strings CSV to missing-copy & font QA | `sw-mob-screenshot-frame-localization` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
