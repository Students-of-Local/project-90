---
name: n94-general-ops-11
description: N94 General Ops 11
---

# N94 General Ops 11

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject + Keys to `workflow` Mapping

| Memo Subject / Request Title | Bullet Keys | `workflow` |
| --- | --- | --- |
| hOCR XHTML OCR output parsed to bbox rects & reading-order text | `words, has_bbox` | `std-hocr-xhtml-page-bbox-extract` |
| IIIF Image API 3.0 URL syntax parser & canonical transform check | `region, fmt` | `std-iiif-image-v3-url-parse` |
| MARC21 008 40-char fixed-length field decoder & generator | `len_chars, lang` | `std-marc21-008-fixed-field-parse` |
| MARC21 245 title non-filing indicator 2 & ISBD punctuation audit | `ind2, title_txt` | `std-marc21-245-nonfiling-ind` |
| MARC21 600/610/650/651 subject fields audited for $2 thesaurus rules | `tag, src_code` | `std-marc21-authority-6xx-lint` |
| MARC21 020 ISBN fields cleaned separating $a, $q qualifier & $z | `isbn, qual` | `std-marc21-isbn-020-clean` |
| Legacy MARC-8 / ANSEL library character encodings decoded to UTF-8 NFC | `enc, nfc_ok` | `std-marc8-ansel-to-utf8` |
| MARCXML <-> ISO 2709 binary MARC21 lossless round-trip codec | `rec_bytes, leader_ok` | `std-marcxml-to-iso2709-roundtrip` |
| UNIMARC (010/200/210/606/700) bibliographic fields mapped to MARC21 | `unimarc_tag, has_sub` | `std-unimarc-to-marc21-field-map` |
| Authority records aligning VIAF, ISNI & LCNAF URIs and life dates | `sources, birth_yr` | `std-viaf-isni-lcnaf-align` |
| Zotero Better BibTeX JSON audited for citationKey, itemType & dates | `cite_key, item_type` | `std-zotero-betterbibtex-json-lint` |
| Bibliographic dates ('Spring 2021', 'c. 1998') to ISO EDTF strings | `yr, approx` | `std-zotero-csl-date-edtf-parse` |
| Photo shoot specs to deterministic ImageMagick/vips resize & EXIF manifest | `max_px, count` | `exif-watermark-batch` |
| ffprobe/ebur128 audio stats to safe ffmpeg loudnorm two-pass args | `lufs, target_lufs` | `podcast-loudness-plan` |
| ffprobe JSON + platform spec (YouTube/Broadcast/AppStore) to QA report | `platform, fps` | `broadcast-spec-ffprobe-qa` |
| EPUB3 OPF/NCX manifest & spine XML to broken-ref & metadata audit | `manifest, spine` | `epub-opf-toc-validate` |
| Client photo batch EXIF dump to resolution, color-space & naming QA | `color_sp, min_px` | `exif-photo-deliverable-qa` |
| Upload Mbps + resolution/fps target to safe OBS/RTMP encoder JSON | `up_mbps, fps` | `livestream-bitrate-plan` |
| Total booklet pages (divisible by 4) to saddle-stitch printer spread order | `pages, trim_in` | `magazine-imposition-map` |
| Video edit music log to ASCAP/BMI cue-sheet with exact duration sums | `cues_sec, pro_org` | `music-pro-cue-sheet` |

## Extraction Rules

1. Match BOTH the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` AND its bullet keys to one exact row above, then copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"` or `"abc-xyz"`) -> plain JSON string with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
