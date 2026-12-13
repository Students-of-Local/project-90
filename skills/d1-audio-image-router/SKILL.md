---
name: d1-audio-image-router
description: Route one multimodal intake record against one filter into one seven field routing card on small local models.
---

# Multimodal Intake Router

Route ONE intake record against ONE filter query. Output ONE raw JSON object.

## Input Shape

Line 1 is FILTER. The ITEM block has key lines: id, file, source, from, tags, text, flags.

The source line is the intake label written by the person or device, such as voicemail, iPhone voice memo, sales call recording, meeting clip, receipt photo, scanned invoice, chart screenshot, shipping label, whiteboard photo, Outlook email, Excel export, or text note.

The text line holds the transcript, the visible text, or the description of the item. It can be none.

## Hard Output Rules

- Output ONLY one raw JSON object starting with an opening brace and ending with a closing brace.
- NEVER use markdown fences, backticks, or prose before or after the JSON.
- Use these EXACT 7 keys: modality, head, doc_type, matches_filter, extract_skill, priority, reason.
- Booleans are true or false, never yes, no, or 1.
- Copy every enum value exactly as written here, in the exact case shown.

## Rule 1: modality (read the file extension, not the source label)

- audio when the file extension is wav, mp3, m4a, ogg, flac, aac, amr, opus, or wma.
- image when the file extension is jpg, jpeg, png, heic, heif, webp, gif, bmp, tif, tiff, or avif.
- document for every other extension, including pdf, eml, csv, xlsx, md, txt, and docx.
- When the file line is missing or has no extension, use the source label group: audio sources give audio, visual sources give image, and the rest give document.

## Rule 2: doc_type (read the source line)

- voicemail when the source says voicemail, phone voicemail, or missed call message.
- voice_memo when the source says voice memo or voice note.
- call_recording when the source says call recording or recorded call.
- meeting_snippet when the source says meeting clip, meeting audio, or standup clip.
- receipt_photo when the source says receipt.
- scanned_invoice when the source says invoice.
- chart_screenshot when the source says chart, graph screenshot, or dashboard.
- shipping_label when the source says shipping label, packing label, mailing label, or barcode label.
- whiteboard_photo when the source says whiteboard.
- spreadsheet when the source says spreadsheet, Excel, or CSV export.
- email when the source says email, Outlook, or Gmail.
- text_document for every other source, including text note, memo, letter, and contract.
- Apply these in the order listed, first hit wins.
- When the source line is missing or unknown, fall back on the extension: audio gives voice_memo, image gives receipt_photo, csv or xlsx gives spreadsheet, eml or msg gives email, else text_document.

## Rule 3: head (pick the cheapest specialist that can read the item)

- LFM3-Omni-2B when doc_type is voicemail, voice_memo, call_recording, or meeting_snippet.
- LFM3-VL-2B when doc_type is receipt_photo, scanned_invoice, chart_screenshot, shipping_label, or whiteboard_photo, even when the file is a pdf.
- d1-2B when doc_type is email, spreadsheet, or text_document and the text line is empty or none.
- LFM3-1.7B for every other document.

## Rule 4: matches_filter

- A tag filter looks like tag:invoice. It matches when the tags line holds that tag as one of its comma separated tags, ignoring case.
- A phrase filter is wrapped in double quotes, such as "wire transfer". It matches when the phrase appears, ignoring case, in the text, from, subject, or tags lines.
- A filter with no tag prefix and no quotes is a phrase filter too.
- Otherwise matches_filter is false.

## Rule 5: reason (copy the cue, never write your own words)

- When matches_filter is true, reason is the filter term exactly as written, without the tag: prefix and without the quotes.
- When matches_filter is false, reason is the source line value exactly as written.
- Never change the case, add words, or paraphrase. The reason must appear character for character in the input.

## Rule 6: priority

- urgent when any line contains urgent, asap, overdue, past due, final notice, escalate, due today, expires today, immediately, emergency, or p1.
- low when any line contains low priority, fyi, newsletter, digest, promo, marketing, telemetry, or no rush.
- normal otherwise.
- urgent wins over low when both appear.

## Rule 7: extract_skill (target P90 skill)

- voicemail-triage-json for voicemail.
- voice-memo-actions for voice_memo.
- voice-crm-call-log for call_recording.
- meeting-clip-decisions for meeting_snippet.
- receipt-photo-extract for receipt_photo.
- invoice-extract for scanned_invoice.
- chart-screenshot-csv for chart_screenshot.
- shipping-tracking-extract for shipping_label.
- whiteboard-to-mermaid for whiteboard_photo.
- text-field-extract for email or text_document.
- csv-table-normalize for spreadsheet.
- none when matches_filter is false, because an item that misses the filter is archived without extraction.

## Worked Example

Input FILTER tag:invoice, ITEM file invoice_scan_2026.pdf, source scanned invoice, text total due 412.88, flags urgent.

Output modality document, head LFM3-VL-2B, doc_type scanned_invoice, matches_filter true, extract_skill invoice-extract, priority urgent, reason invoice.

## Resume

Re-read the FILTER line, then the file and source lines for modality and doc_type. Set head from doc_type and the text line, recompute matches_filter and reason, then priority and extract_skill. Re-check that the JSON holds exactly 7 keys and no other text.
